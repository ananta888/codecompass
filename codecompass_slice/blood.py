"""Produce a self-contained, separately indexed Blood/Python evidence bundle."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ananta_codecompass.graph_store import CodeCompassGraphStore

from .blood_checks import crosshair, digest, run_cases
from .blood_compiler import Toolchain, check
from .blood_python import translate
from .blood_symbols import REVISION, BloodError, link_blood_modules, parse_blood_module, symbol_id
from .manifest import RepositorySnapshot, SnapshotFile, compute_manifest_hash, language_for_path, read_repository_file
from .python_symbols import build_python_symbol_index, symbol_id_for
from .records import _graph_edge_record, build_slice_records


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--repo", type=Path, required=True, help="repository containing the Blood specification")
    parser.add_argument("--source", required=True, help="repository-relative .blood file")
    parser.add_argument("--out", type=Path, required=True, help="new evidence directory outside the repository")
    parser.add_argument("--test", action="store_true", help="run generated Python on boundary cases")
    parser.add_argument("--hypothesis", action="store_true", help="add deterministic generated cases to --test")
    parser.add_argument("--crosshair", action="store_true", help="check the emitted PEP 316 contract")
    parser.add_argument("--compiler", type=Path, help="trusted Blood executable for isolated check/map/show")
    parser.add_argument("--compiler-sha256", help="independently reviewed compiler digest")
    parser.add_argument("--verify", action="store_true", help="also require the toolchain's optional verify command")
    parser.add_argument("--pretty", action="store_true")


def _json(data: dict) -> bytes:
    return (json.dumps(data, sort_keys=True, indent=2) + "\n").encode()


def _graph(folder: Path, report: dict, mapping: dict, sources: dict[str, bytes]) -> None:
    files = tuple(
        SnapshotFile(path, report["files"][path], len(raw), language_for_path(path))
        for path, raw in sorted(sources.items())
    )
    snapshot = RepositorySnapshot(str(folder / "sources"), compute_manifest_hash(files), files, ())
    python = build_python_symbol_index({"translation.py": sources["translation.py"].decode()})
    records = build_slice_records(snapshot, python)
    spec = parse_blood_module("spec.blood", sources["spec.blood"].decode())
    if spec["errors"] or len(spec["symbols"]) != 1 or python.parse_errors:
        raise BloodError("cannot index the translation pair")
    blood, _ = link_blood_modules({"spec.blood": spec})
    records.extend(blood)
    source = symbol_id("spec.blood", spec["symbols"][0])
    target = symbol_id_for("translation.py", report["symbol"])
    records.extend(
        [
            _graph_edge_record(source, target, "translated_to", 1.0),
            {
                "_provenance": {"output_kind": "transform_artifacts"},
                "source": source,
                "target": target,
                "source_map": mapping,
                "receipt_sha256": digest(_json(report)),
            },
        ]
    )
    for side, subject, file in (("blood", source, "spec.blood"), ("python", target, "translation.py")):
        key = "receipt:" + side
        records.append(
            {
                "_provenance": {"output_kind": "graph_nodes"},
                "id": key,
                "kind": "verification",
                "name": side,
                "file": file,
                "content": report[side]["status"],
                "attributes": {"files": report["files"], "grammar": REVISION, **report[side]},
            }
        )
        records.append(_graph_edge_record(subject, key, "checked_by", 1.0))
    CodeCompassGraphStore(index_path=folder / "graph.json").rebuild_from_output_records(
        records=records, manifest_hash=snapshot.manifest_hash
    )


def execute(args: argparse.Namespace) -> dict:
    if bool(args.compiler) != bool(args.compiler_sha256) or (args.verify and not args.compiler):
        raise BloodError("compiler checks require --compiler and --compiler-sha256")
    folder = args.out.resolve()
    if folder.is_relative_to(args.repo.resolve()) or args.out.exists() or args.out.is_symlink():
        raise BloodError("--out must be a new directory outside the repository")
    path = args.source
    if not path.endswith(".blood") or path != Path(path).as_posix():
        raise BloodError("expected a repository-relative .blood file")
    raw, reason = read_repository_file(args.repo, path)
    if raw is None:
        raise BloodError(f"unavailable Blood source: {reason}")
    program = translate(raw.decode())
    python = program.python.encode()
    cases, version = run_cases(program, args.hypothesis) if args.test or args.hypothesis else ([], "")
    symbolic = crosshair(program) if args.crosshair else {"status": "not_run"}
    commands = []
    if args.compiler:
        commands = check(Toolchain(args.compiler, args.compiler_sha256, args.verify), raw, program, cases)
    artifacts = {"spec.blood": raw, "translation.py": python}
    files = {path: digest(data) for path, data in artifacts.items()}
    mapping = {"schema": "codecompass.blood.map.v1", "source": path, "files": files, "entries": program.mapping}
    violations = any(case["outcome"] == "ensures_violation" for case in cases)
    returned = sum(case["outcome"] == "returned" for case in cases)
    status = "emitted"
    if cases:
        status = "sampled" if returned else "no_returning_cases"
    if violations or symbolic["status"] == "counterexample":
        status = "counterexample"
    report = {
        "schema": "codecompass.blood.receipt.v1",
        "source": path,
        "symbol": program.name,
        "grammar": REVISION,
        "files": files,
        "map_sha256": digest(_json(mapping)),
        "blood": {
            "status": "compiler_checked" if commands else "subset_checked",
            "proof": "none",
            "commands": commands,
            "verify_requested": args.verify,
        },
        "python": {
            "status": status,
            "proof": "none",
            "equivalence_proved": False,
            "python_version": sys.version.split()[0],
            "cases": cases,
            "returning_cases": returned,
            "hypothesis_version": version,
            "crosshair": symbolic,
            "differential_cases": returned if commands else 0,
        },
    }
    folder.mkdir(parents=True, mode=0o700)
    sources = folder / "sources"
    sources.mkdir()
    for name, data in artifacts.items():
        (sources / name).write_bytes(data)
    (folder / "map.json").write_bytes(_json(mapping))
    _graph(folder, report, mapping, artifacts)
    (folder / "receipt.json").write_bytes(_json(report))
    return {
        "out": str(folder),
        "receipt_sha256": digest(_json(report)),
        "blood": report["blood"]["status"],
        "python": status,
        "cases": len(cases),
        "equivalence_proved": False,
    }
