"""Paired, sigma-normalized RMSE comparisons against the default mesh and the Oracle family.

This implements protocol ``cae-mesh-rmse-v1`` (paper section "Outcome verification and scoring"). Every
field table is an (n, 2) float64 array of [value, domain_id] in sampling-grid order. A
row is usable only when both its value and its domain ID are finite. Each RMSE compares
two solutions on the rows that every participating table can use, and is divided by
sigma, the population standard deviation of the original Oracle over its own usable rows.
The field comparison runs locally with NumPy.
"""
import io
import math

import numpy as np

PROTOCOL = "cae-mesh-rmse-v1"
IMPROVEMENT = 0.01
COVERAGE = 0.9
ADMISSION_FACTOR = 2.0
ADMISSION_OFFSET = 0.05
NORMAL, ORIGINAL, H080, H064 = "normal", "oracle-original", "oracle-h080", "oracle-h064"
CONTROLS = (NORMAL, ORIGINAL, H080, H064)
ORACLES = (ORIGINAL, H080, H064)
WIN, LOSS, UNDECIDED = "win", "loss", "undecided"


class Incomparable(ValueError):
    """The tables share too few usable rows, or their difference is not representable.

    Once the references are verified, only a submitted table can cause this, so the
    verifier treats it as a submission defect rather than an internal error.
    """


def rmse(a, b):
    """Root-mean-square difference of two equally long value vectors.

    Finite inputs whose squared differences overflow are rescaled by their largest
    magnitude, so the result is finite unless the RMSE itself exceeds the float range.
    """
    a, b = np.asarray(a, float), np.asarray(b, float)
    with np.errstate(over="ignore", invalid="ignore"):
        value = float(np.sqrt(np.mean(np.square(a - b))))
        if not math.isfinite(value) and a.size and np.isfinite(a).all() and np.isfinite(b).all():
            scale = float(max(np.abs(a).max(), np.abs(b).max()))
            value = scale * float(np.sqrt(np.mean(np.square(a / scale - b / scale))))
    return value


def finite(record):
    """Raise Incomparable unless every number in a measurement record is finite."""
    numbers = [x for v in record.values() for x in (v if isinstance(v, list) else [v])]
    if not all(math.isfinite(x) for x in numbers):
        raise Incomparable("The submitted values are too large to compare with the references")
    return record


def usable(table):
    """Rows whose value and domain ID are both finite."""
    table = np.asarray(table)
    if table.ndim != 2 or table.shape[1] != 2:
        raise ValueError(f"Expected an (n, 2) field table, got {table.shape}")
    return np.isfinite(table).all(axis=1)


def oracle_scale(original):
    """Return (sigma, range) of the original Oracle over its own usable rows."""
    values = np.asarray(original, float)[usable(original), 0]
    if values.size < 2:
        raise ValueError("The original Oracle has fewer than two usable samples")
    sigma, span = float(np.std(values)), float(values.max() - values.min())
    if not math.isfinite(sigma) or sigma <= 0 or not math.isfinite(span):
        raise ValueError("The original Oracle field has no positive finite spatial scale")
    return sigma, span


def measure(tables, original=1):
    """Restrict tables to their common usable rows.

    ``original`` is the index of the original Oracle in ``tables``. Sigma comes from the
    original Oracle's own usable rows, not from the common mask. Returns
    (values on the common mask, sigma, common row count).
    """
    tables = [np.asarray(t, float) for t in tables]
    if len({t.shape for t in tables}) != 1:
        raise ValueError("Field tables have different dimensions")
    mask = np.logical_and.reduce([usable(t) for t in tables])
    count = int(np.count_nonzero(mask))
    if count < 2:
        raise Incomparable("Fewer than two common usable samples")
    sigma, _ = oracle_scale(tables[original])
    return [t[mask, 0] for t in tables], sigma, count


def admission(normal, original, h080, h064):
    """Admission of one field from the four control tables (the agent is not in the mask)."""
    (n, o, a, b), sigma, count = measure([normal, original, h080, h064])
    distance = rmse(n, o) / sigma
    drift = max(rmse(o, a), rmse(o, b), rmse(a, b)) / sigma
    return {"N": distance, "D": drift, "sigma": sigma, "sample_count": count,
            "admitted": bool(distance > ADMISSION_FACTOR * drift + ADMISSION_OFFSET)}


def deltas(normal, original, h080, h064, agent):
    """Normalized RMSE improvements of the agent on the five-way common mask."""
    (n, o, a, b, x), sigma, count = measure([normal, original, h080, h064, agent])
    return finite({"sample_count": count, "sigma": sigma,
                   "normal_delta": [(rmse(n, r) - rmse(x, r)) / sigma for r in (o, a, b)],
                   "oracle_delta": [(rmse(o, r) - rmse(x, r)) / sigma for r in (a, b)]})


def compare(rows, admitted):
    """Directional decision over per-field delta rows (positive favours the agent).

    WIN: an admitted field improves by more than the threshold against every reference
    while no field, admitted or not, worsens by more than the threshold against any.
    LOSS is the mirror image. Only admitted fields can decide; every field can block.
    """
    rows = {field: [float(x) for x in row] for field, row in rows.items()}
    admitted = list(admitted)
    if not set(admitted) <= set(rows) or any(not row or not all(map(math.isfinite, row))
                                             for row in rows.values()):
        raise ValueError("Comparison rows must be finite and cover every admitted field")
    if (any(min(rows[f]) > IMPROVEMENT for f in admitted)
            and all(min(row) >= -IMPROVEMENT for row in rows.values())):
        return WIN
    if (any(max(rows[f]) < -IMPROVEMENT for f in admitted)
            and all(max(row) <= IMPROVEMENT for row in rows.values())):
        return LOSS
    return UNDECIDED


def coverage(agent, original):
    """Share of the original Oracle's usable rows that the agent can also use."""
    reference = usable(original)
    total = int(np.count_nonzero(reference))
    if not total:
        raise ValueError("The original Oracle has no usable samples")
    return int(np.count_nonzero(reference & usable(agent))) / total


def nrmse(agent, reference, original):
    """Descriptive error of the agent against one reference on their pairwise mask."""
    mask = usable(agent) & usable(reference)
    count = int(np.count_nonzero(mask))
    if count < 2:
        raise Incomparable("Fewer than two common usable samples")
    sigma, span = oracle_scale(original)
    error = rmse(np.asarray(agent, float)[mask, 0], np.asarray(reference, float)[mask, 0])
    return finite({"sample_count": count, "rmse": error, "nrmse_sigma": error / sigma,
                   "nrmse_range": error / span})


def admit(controls, fields):
    """Per-field admission for a task; ``controls`` maps role -> field -> table."""
    result = {field: admission(*(controls[role][field] for role in CONTROLS)) for field in fields}
    return result, [field for field in fields if result[field]["admitted"]]


def judge(controls, agent, fields, admitted):
    """Optimization verdicts and integer rewards for one valid submission."""
    measurements = {field: deltas(*(controls[role][field] for role in CONTROLS), agent[field])
                    for field in fields}
    vs_normal = compare({f: m["normal_delta"] for f, m in measurements.items()}, admitted)
    vs_oracle = compare({f: m["oracle_delta"] for f, m in measurements.items()}, admitted)
    return {"measurements": measurements, "vs_normal": vs_normal, "vs_oracle": vs_oracle,
            "reward": {"beats_normal": int(vs_normal == WIN), "beats_oracle": int(vs_oracle == WIN)}}


def load_fields(data, fields, rows):
    """Read a trusted fields.npz (bytes) with exactly one (rows, 2) float64 array per field."""
    expected = {name + ".npy" for name in fields}
    with np.load(io.BytesIO(data), allow_pickle=False) as archive:
        members = archive.zip.namelist()
        if len(members) != len(expected) or set(members) != expected:
            raise ValueError("Reference fields must contain exactly one array per requested field")
        tables = {}
        for name in fields:
            table = archive[name]
            if table.shape != (rows, 2) or table.dtype.kind != "f" or table.dtype.itemsize != 8:
                raise ValueError(f"Expected a ({rows}, 2) float64 reference array for {name}")
            tables[name] = table.astype(np.float64)
    return tables
