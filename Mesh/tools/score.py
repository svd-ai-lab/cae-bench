"""Compare exported fields on the fixed example grid using the paper's scoring protocol."""
import argparse
import json
import math
from pathlib import Path

import field_rmse as fr


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("fields", type=Path, help="fields.npz exported from the submission or recovery replay")
    parser.add_argument("controls", type=Path, help="Directory of reference role directories")
    args = parser.parse_args()
    spec = json.loads((args.case / "case.json").read_text())
    grid = json.loads((args.case / "sampling.json").read_text())
    fields = list(spec["fields"])
    rows = math.prod(grid["shape"])

    def read(path):
        return fr.load_fields(path.read_bytes(), fields, rows)

    candidate = read(args.fields)
    original = read(args.controls / "original/fields.npz")
    covered = {name: fr.coverage(candidate[name], original[name]) for name in fields}
    result = {"coverage": covered}
    if any(value < fr.COVERAGE for value in covered.values()):
        result["status"] = "insufficient field coverage"
    elif spec["regime"] == "Optimization":
        controls = {fr.ORIGINAL: original}
        for role, directory in ((fr.NORMAL, "default"), (fr.H080, "refined-1"), (fr.H064, "refined-2")):
            controls[role] = read(args.controls / directory / "fields.npz")
        admission, admitted = fr.admit(controls, fields)
        if not admitted:
            raise ValueError("Local controls do not satisfy the paper's admission rule for any field")
        result.update(admission=admission, **fr.judge(controls, candidate, fields, admitted))
    else:
        result["status"] = "comparable fields"
        result["field_error"] = {name: fr.nrmse(candidate[name], original[name], original[name]) for name in fields}
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
