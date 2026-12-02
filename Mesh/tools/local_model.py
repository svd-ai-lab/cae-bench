"""Build an input, run a control or replay a submitted mesh in a local COMSOL installation."""
import argparse
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

TOOLS = Path(__file__).resolve().parent


def transplant(frozen, submitted, target):
    """Transfer the mesh sequence and its binary payloads into the frozen study."""
    pattern = rb"<MeshList\b[^>]*>.*?</MeshList>"
    with ZipFile(frozen) as base, ZipFile(submitted) as mesh:
        doc = base.read("dmodel.xml")
        original, = re.findall(pattern, doc, re.S)
        replacement, = re.findall(pattern, mesh.read("dmodel.xml"), re.S)
        resources = {el.get("resource") for el in ElementTree.fromstring(replacement).iter()
                     if el.get("resource")}
        if not resources or not all(re.fullmatch(r"mesh\d+\.mphbin", r) for r in resources):
            raise ValueError("Expected a saved mesh with its native mesh payloads")
        with ZipFile(target, "x") as out:
            for entry in base.infolist():
                if entry.filename not in resources:
                    data = doc.replace(original, replacement, 1) if entry.filename == "dmodel.xml" else base.read(entry)
                    out.writestr(entry, data)
            for name in sorted(resources):
                out.writestr(mesh.getinfo(name), mesh.read(name))


def run_java(work, name, source, marker):
    (work / f"{name}.java").write_text(source)
    subprocess.run(["comsol", "compile", f"{name}.java"], cwd=work, check=True)
    if not (work / f"{name}.class").is_file():
        raise RuntimeError(f"Compilation failed for {name}")
    command = ["comsol", "batch", "-np", "2", "-inputfile", f"{name}.class",
               "-nosave", "-batchlog", f"{name}.log"]
    result = subprocess.run(command, cwd=work, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT)
    print(result.stdout, flush=True)
    if result.returncode or marker not in result.stdout.splitlines():
        log = work / f"{name}.log"
        if log.is_file():
            print(log.read_text(errors="replace"))
        raise RuntimeError(f"{name} did not reach {marker}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "original", "default", "refined-1", "refined-2", "replay"))
    parser.add_argument("case", type=Path, help="Example directory containing case.json")
    parser.add_argument("source", type=Path, help="Upstream MPH for prepare/original/refined; frozen input for default/replay")
    parser.add_argument("output", type=Path, help="New MPH file to write")
    parser.add_argument("--mesh", type=Path, help="Submitted mesh.mph for replay")
    args = parser.parse_args()
    if args.output.exists():
        parser.error(f"Output already exists: {args.output}")
    if bool(args.mesh) != (args.action == "replay"):
        parser.error("Use --mesh only with replay")
    spec = json.loads((args.case / "case.json").read_text())
    source = args.source.resolve(strict=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent.resolve()) as tmp:
        work = Path(tmp)
        if args.action == "replay":
            transplant(source, args.mesh, work / "source.mph")
        else:
            (work / "source.mph").symlink_to(source)
        if args.action == "prepare":
            run_java(work, "PrepareInput", (TOOLS / "PrepareInput.java").read_text(), "PREPARE_SUCCESS")
            product = work / "model.mph"
        else:
            if args.action.startswith("refined"):
                recipe = args.case / "Prepare.java.in"
                if not recipe.is_file():
                    parser.error("This example has no published refinement recipe")
                level = spec["refinement_levels"][0 if args.action == "refined-1" else 1]
                run_java(work, "Prepare", recipe.read_text().replace("@LEVEL@", str(level)), "PREPARED_OK")
            template = (TOOLS / "Solve.java.in").read_text()
            template = template.replace("@STUDY@", json.dumps(spec.get("study", "")))
            template = template.replace("@MODEL@", "prepared.mph" if args.action.startswith("refined") else "source.mph")
            template = template.replace("@DEFAULT@", str(args.action == "default").lower())
            run_java(work, "Solve", template, "SOLVE_OK")
            product = work / "solved.mph"
        if not product.is_file():
            raise RuntimeError("COMSOL did not produce the requested MPH")
        shutil.move(str(product), str(args.output))


if __name__ == "__main__":
    main()
