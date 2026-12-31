"""Produce a self-contained, separately indexed Blood/Python evidence bundle."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path

from ananta_codecompass.graph_store import CodeCompassGraphStore

from . import blood_native
from .blood_checks import Case, crosshair, digest, run_cases, run_vectors
from .blood_compiler import Toolchain, check, check_native
from .blood_python import Translation, translate
from .blood_symbols import REVISION, BloodError, link_blood_modules, parse_blood_module, symbol_id
from .manifest import RepositorySnapshot, SnapshotFile, compute_manifest_hash, language_for_path, read_repository_file
from .python_symbols import build_python_symbol_index, symbol_id_for
from .records import _graph_edge_record, build_slice_records


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--repo", type=Path, required=True, help="repository containing the Blood specification")
    parser.add_argument("--source", required=True, help="repository-relative .blood file")
    parser.add_argument("--out", type=Path, required=True, help="new evidence directory outside the repository")
    parser.add_argument("--source-sha256", help="require the exact source digest from a query result")
    parser.add_argument("--domain", help="inclusive nonnegative i64 grid, e.g. 0..15 (up to 256 tuples)")
    parser.add_argument("--native-tools", type=Path, help="pinned v0.0.28 tool directory for --domain")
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
        attributes = {"files": report["files"], "grammar": REVISION, **report[side]}
        if "domain" in report:
            attributes.pop("cases", None)
            if "mismatches" in attributes:
                attributes["mismatch_count"] = len(attributes.pop("mismatches"))
            attributes.update(domain=report["domain"], receipt_sha256=digest(_json(report)))
        records.append(
            {
                "_provenance": {"output_kind": "graph_nodes"},
                "id": key,
                "kind": "verification",
                "name": side,
                "file": file,
                "content": report[side]["status"],
                "attributes": attributes,
            }
        )
        records.append(_graph_edge_record(subject, key, "checked_by", 1.0))
    CodeCompassGraphStore(index_path=folder / "graph.json").rebuild_from_output_records(
        records=records, manifest_hash=snapshot.manifest_hash
    )


@dataclass(frozen=True)
class _Options:
    repo: Path
    source: str
    out: Path
    source_sha256: str | None
    domain: str | None = None
    native_tools: Path | None = None
    test: bool = False
    hypothesis: bool = False
    crosshair: bool = False
    compiler: Path | None = None
    compiler_sha256: str | None = None
    verify: bool = False


def execute(args: argparse.Namespace) -> dict:
    if bool(args.compiler) != bool(args.compiler_sha256) or (args.verify and not args.compiler):
        raise BloodError("compiler checks require --compiler and --compiler-sha256")
    if args.domain is not None:
        if args.compiler or args.test or args.hypothesis or args.crosshair:
            raise BloodError("run --domain separately from sampling, symbolic and custom compiler options")
        return run_domain(
            args.repo,
            args.source,
            args.out,
            args.domain,
            source_sha256=args.source_sha256,
            native_tools=args.native_tools,
        )
    if args.native_tools:
        raise BloodError("--native-tools requires --domain")
    return _run(
        _Options(
            args.repo,
            args.source,
            args.out,
            args.source_sha256,
            test=args.test,
            hypothesis=args.hypothesis,
            crosshair=args.crosshair,
            compiler=args.compiler,
            compiler_sha256=args.compiler_sha256,
            verify=args.verify,
        )
    )


def run_domain(
    repo: Path,
    source: str,
    out: Path,
    domain: str,
    *,
    source_sha256: str | None = None,
    native_tools: Path | None = None,
) -> dict:
    """Local agent API. Use the digest from the selected RAG hit to prevent stale translations."""
    if not isinstance(domain, str):
        raise BloodError("expected an explicit domain")
    if native_tools and native_tools.resolve().is_relative_to(repo.resolve()):
        raise BloodError("native tools must be outside the repository")
    return _run(_Options(repo, source, out, source_sha256, domain, native_tools))


def _compare_native(
    tools: Path,
    raw: bytes,
    program: Translation,
    vectors: list[tuple[int, ...]],
    cases: list[Case],
) -> tuple[list[dict], dict[str, bytes], list[dict]]:
    commands, evidence = check_native(tools, raw, program, vectors)
    observed = blood_native.observations(json.loads(evidence["native.json"]), program.namespace, len(vectors))
    mismatches = [
        {"args": case["args"], "python": case["result"], "native": value}
        for case, value in zip(cases, observed, strict=True)
        if case["result"] != value
    ]
    return commands, evidence, mismatches


def _run(args: _Options) -> dict:
    folder = args.out.resolve()
    if folder.is_relative_to(args.repo.resolve()) or args.out.exists() or args.out.is_symlink():
        raise BloodError("--out must be a new directory outside the repository")
    path = args.source
    if not path.endswith(".blood") or path != Path(path).as_posix():
        raise BloodError("expected a repository-relative .blood file")
    raw, reason = read_repository_file(args.repo, path)
    if raw is None:
        raise BloodError(f"unavailable Blood source: {reason}")
    if args.source_sha256 is not None and digest(raw) != args.source_sha256:
        raise BloodError("source SHA-256 mismatch, refresh the index and query again")
    program = translate(raw.decode())
    python = program.python.encode()
    vectors = blood_native.grid(program, args.domain) if args.domain is not None else []
    if vectors:
        cases, version = run_vectors(program, vectors), ""
    else:
        cases, version = run_cases(program, args.hypothesis) if args.test or args.hypothesis else ([], "")
    symbolic = crosshair(program) if args.crosshair else {"status": "not_run"}
    commands = []
    evidence = {}
    if args.compiler and args.compiler_sha256:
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
    parity = "not_requested"
    mismatches = []
    if vectors:
        if len(cases) != len(vectors) or any(
            c["args"] != list(v) or (c["outcome"] == "returned" and type(c["result"]) is not int)
            for c, v in zip(cases, vectors, strict=True)
        ):
            raise BloodError("invalid bounded Python observations")
        status = "bounded_passed" if returned == len(vectors) else "domain_failed"
        if args.native_tools:
            parity = "not_run"
            if status == "bounded_passed":
                commands, evidence, mismatches = _compare_native(args.native_tools, raw, program, vectors, cases)
                parity = "mismatch" if mismatches else "finite_match"
                if mismatches:
                    status = "translation_mismatch"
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
    if vectors:
        report["domain"] = {"inclusive": args.domain, "arity": len(program.parameters), "cases": len(vectors)}
        report["passed"] = status == "bounded_passed" and parity in {"finite_match", "not_requested"}
        report["python"].update(native_parity=parity, mismatches=mismatches)
        if evidence:
            report["blood"].update(
                engine="native",
                compiler_version=blood_native.VERSION,
                runtime_cases=len(vectors),
                store_sha256=blood_native.STORE,
                clang_sha256=blood_native.CLANG,
                evidence={name: digest(data) for name, data in evidence.items()},
            )
    folder.mkdir(parents=True, mode=0o700)
    if evidence:
        (folder / "native").mkdir()
        for name, data in evidence.items():
            (folder / "native" / name).write_bytes(data)
    sources = folder / "sources"
    sources.mkdir()
    for name, data in artifacts.items():
        (sources / name).write_bytes(data)
    (folder / "map.json").write_bytes(_json(mapping))
    _graph(folder, report, mapping, artifacts)
    (folder / "receipt.json").write_bytes(_json(report))
    result = {
        "out": str(folder),
        "receipt_sha256": digest(_json(report)),
        "blood": report["blood"]["status"],
        "python": status,
        "cases": len(cases),
        "equivalence_proved": False,
    }
    if vectors:
        result.update(
            passed=report["passed"],
            source_sha256=files["spec.blood"],
            domain=report["domain"],
            native_parity=parity,
            mismatch_count=len(mismatches),
        )
        if not report["passed"]:
            result["first_failure"] = (
                mismatches[0] if mismatches else next(case for case in cases if case["outcome"] != "returned")
            )
    return result
