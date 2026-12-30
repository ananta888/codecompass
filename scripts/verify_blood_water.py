"""Run with .venv/bin/python -m scripts.verify_blood_water --tools DIR --out NEW_DIR."""

import argparse
import hashlib
import itertools
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from ananta_codecompass.graph_store import CodeCompassGraphStore
from codecompass_slice.blood_python import translate
from codecompass_slice.blood_symbols import BloodError, link_blood_modules, parse_blood_module, symbol_id
from codecompass_slice.manifest import scan_repository
from codecompass_slice.python_symbols import build_python_symbol_index, symbol_id_for
from codecompass_slice.records import _graph_edge_record, build_slice_records
from scripts.blood_water_native import DOMAIN, NAMES, PINS, ROOT, native, sha

GRID = tuple(itertools.product(DOMAIN, repeat=2))
DRIVER = """
import json
for x in range(16):
    for c in range(16):
        try:
            wrong = mutant(x, c)
        except AssertionError as error:
            if str(error) != "ensures_violation":
                raise
            wrong = "ensures_violation"
        print(json.dumps([x, c, surface(x, c), underground(x, c), wrong]))
"""


def _save(path: Path, data: dict | list) -> None:
    path.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def _cli(out: Path, *args: str) -> dict:
    cli = Path(sys.executable).with_name("codecompass")
    result = subprocess.run(
        [str(cli), *args],
        cwd=out,
        env={"PATH": "/usr/bin"},
        timeout=100,
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if result.returncode:
        raise BloodError(f"CodeCompass {args[0]} failed: {(result.stdout + result.stderr)[:400]!r}")
    return json.loads(result.stdout)


def python_rows(sources: Path) -> list[list]:
    """Check emitted bytes against the closed lowering before running them, with no repository imports."""
    units = []
    originals = {}
    for name in NAMES:
        source = (sources / f"{name}.blood").read_bytes()
        if hashlib.sha256(source).hexdigest() != PINS["fixture"][f"{name}.blood"]:
            raise BloodError("unreviewed fixture")
        originals[name] = source.decode()
        code = translate(originals[name]).python
        if code.encode() != (sources / f"{name}.py").read_bytes():
            raise BloodError("translated artifact differs from checked lowering")
        units.append(code)
    original = originals["surface"]
    mutant = original.replace("fn surface(", "fn mutant(").replace("input - capacity }", "input - capacity + 1 }")
    units.append(translate(mutant).python)
    with tempfile.TemporaryDirectory() as folder:
        result = subprocess.run(
            [sys.executable, "-I", "-S", "-"],
            cwd=folder,
            env={},
            timeout=5,
            input="\n".join([*units, DRIVER]),
            text=True,
            capture_output=True,
            check=True,
        )
    return [json.loads(line) for line in result.stdout.splitlines()]


def compare(samples: list[list], observed: list[list[int]]) -> tuple[dict, list[dict]]:
    rows = []
    clipped = caught = contracts = surface_sum = underground_sum = 0
    for (x, c), sample, actual in zip(GRID, samples, observed, strict=True):
        underground = min(x, c)
        expected = [x - underground, underground]
        if (
            len(sample) != 5
            or sample[:2] != [x, c]
            or any(type(n) is not int for n in sample[:4])
            or sample[2:4] != expected
            or actual != expected
            or any(type(n) is not int for n in actual)
        ):
            raise BloodError(f"water mismatch at ({x}, {c}): oracle={expected}, Python={sample}, Blood={actual}")
        wrong = sample[4]
        if wrong != ("ensures_violation" if c == 0 < x else expected[0] + int(x > c)):
            raise BloodError(f"unexpected mutation behavior at ({x}, {c})")
        clipped += x > c
        caught += wrong != expected[0]
        contracts += wrong == "ensures_violation"
        surface_sum += actual[0]
        underground_sum += actual[1]
        rows.append(
            {
                "input": x,
                "capacity": c,
                "oracle": expected,
                "native": actual,
                "python": sample[2:4],
                "mutant_surface": wrong,
            }
        )
    return {
        "pairs": len(rows),
        "uncut": len(rows) - clipped,
        "clipped": clipped,
        "surface": surface_sum,
        "underground": underground_sum,
        "mutation_caught": caught,
        "caught_by_contract": contracts,
        "caught_by_oracle_only": caught - contracts,
    }, rows


def graph(out: Path, report: dict) -> None:
    sources = out / "sources"
    snapshot = scan_repository(sources)
    index = build_python_symbol_index({f"{n}.py": (sources / f"{n}.py").read_text() for n in NAMES})
    records = build_slice_records(snapshot, index)
    modules = {f"{n}.blood": parse_blood_module(f"{n}.blood", (sources / f"{n}.blood").read_text()) for n in NAMES}
    records.extend(link_blood_modules(modules)[0])
    receipt = "receipt:water"
    records.append(
        {
            "_provenance": {"output_kind": "graph_nodes"},
            "id": receipt,
            "kind": "verification",
            "name": "finite_parity",
            "file": "package.blood",
            "content": "water 0..15 x 0..15",
            "attributes": report,
        }
    )
    for name in NAMES:
        path = f"{name}.blood"
        source = symbol_id(path, modules[path]["symbols"][0])
        target = symbol_id_for(f"{name}.py", name)
        records.append(_graph_edge_record(source, target, "translated_to", 1.0))
        for subject in (source, target):
            records.append(_graph_edge_record(subject, receipt, "checked_by", 1.0))
    CodeCompassGraphStore(index_path=out / "graph.json").rebuild_from_output_records(
        records=records, manifest_hash=snapshot.manifest_hash
    )


def verify(tools: Path, out: Path) -> dict:
    out.mkdir(mode=0o700, parents=True)
    sources = out / "sources"
    sources.mkdir()
    for file, pin in PINS["fixture"].items():
        target = sources / file
        target.write_bytes((ROOT / "examples/blood-water" / file).read_bytes())
        if sha(target) != pin:
            raise BloodError("fixture does not match manifest")
    observed = native(tools, out)
    for name in NAMES:
        result = _cli(
            out,
            "blood",
            "--repo",
            str(sources),
            "--source",
            name + ".blood",
            "--out",
            str(out / name),
            "--compiler",
            str(tools / "blood"),
            "--compiler-sha256",
            PINS["compiler"]["binary_sha256"],
            "--test",
        )
        if result["blood"] != "compiler_checked" or result["receipt_sha256"] != sha(out / name / "receipt.json"):
            raise BloodError("missing compiler receipt")
        (sources / f"{name}.py").write_bytes((out / name / "sources/translation.py").read_bytes())
    totals, rows = compare(python_rows(sources), observed)
    _save(out / "cases.json", rows)
    _save(out / "sources.json", PINS)
    files = [p for p in out.rglob("*") if p.is_file()]
    report = {
        "schema": "codecompass.water.v1",
        "domain": [[0, 15], [0, 15]],
        "order": list(NAMES),
        "blood": {"parse": "accepted", "check": "accepted", "runtime": "native"},
        "python": {"runtime": sys.version.split()[0], "translation": "tested"},
        "finite_parity": True,
        "proof": "none",
        "equivalence_proved": False,
        "totals": totals,
        "sha256": {str(p.relative_to(out)): sha(p) for p in files},
    }
    graph(out, report)
    _save(out / "receipt.json", {**report, "graph_sha256": sha(out / "graph.json")})
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tools", type=Path, required=True, help="directory with verified Blood and Clang")
    parser.add_argument("--out", type=Path, required=True, help="new directory outside the repository")
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(ROOT) or args.out.is_symlink():
        parser.error("use a new directory outside the repository")
    try:
        report = verify(args.tools.resolve(), args.out.resolve())
    except (OSError, ValueError, subprocess.SubprocessError, KeyError, TypeError) as error:
        parser.exit(1, f"Water verification failed: {error}\n")
    print(json.dumps({"out": str(args.out), "receipt_sha256": sha(args.out / "receipt.json"), **report["totals"]}))


if __name__ == "__main__":
    main()
