"""Contract checking and evidence export for CodeCompass."""

import hashlib
import json
from dataclasses import asdict
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from ananta_codecompass.graph_store import CodeCompassGraphStore

from .records import _graph_edge_record
from .verify_model import contract, evaluate, parse, solve
from .verify_tools import check

TOOLS = ("hypothesis", "crosshair", "klee", "lean", "replay")
OK = {"tested", "matched", "checked", "proved_model"}


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def validate_inputs(inputs, bounds):
    if any(type(x) is not int or not bounds[0] <= x <= bounds[1] for x in inputs):
        raise ValueError("tool emitted an input outside the contract")


def verify(source, suffix, data, tools=(), timeout=2000, regression=None):
    if set(tools) - set(TOOLS) or not 1 <= timeout <= 30000:
        raise ValueError("invalid backend or timeout")
    bounds, spec = contract(data)
    name, parts = parse(source, suffix)
    try:
        import z3
    except ImportError as e:
        raise RuntimeError("install z3-solver to use verification") from e
    state, paths, inputs = solve(bounds, parts, spec, suffix, timeout)
    if regression is not None:
        if (
            not isinstance(regression, dict)
            or regression.get("schema") != "codecompass.vectors.v1"
            or regression.get("contract_sha256") != digest(json.dumps(data, sort_keys=True))
        ):
            raise ValueError("regression vectors require the same contract")
        cases = regression.get("cases")
        if not isinstance(cases, list) or not 1 <= len(cases) <= 512:
            raise ValueError("invalid vector count")
        for item in cases:
            if not isinstance(item, dict) or type(item.get("expected")) is not int:
                raise ValueError("invalid regression case")
            validate_inputs([item.get("x")], bounds)
            if evaluate(spec, item["x"]) != item["expected"]:
                raise ValueError("regression oracle mismatch")
        inputs = sorted(set(inputs).union(t["x"] for t in cases))
    evidence = {}
    for tool in TOOLS:
        if tool not in tools:
            continue
        if tool == "replay" and suffix == ".c" and any(p["overflow"]["status"] != "unsat" for p in paths):
            evidence[tool] = {"status": "skipped_overflow_risk"}
            continue
        info = check(tool, bounds, parts, spec, suffix, inputs)
        extra = info.pop("inputs", [])
        validate_inputs(extra, bounds)
        inputs = sorted(set(inputs).union(extra))
        evidence[tool] = {**info, "generated_inputs": extra}
    samples = [{"x": x, "expected": evaluate(spec, x), "model_result": evaluate(parts, x)} for x in inputs]
    if state == "unsat_model" and any(x["expected"] != x["model_result"] for x in samples):
        state = "inconsistent"
    versions = {"z3": z3.get_version_string()}
    for package in ("crosshair-tool", "hypothesis"):
        try:
            versions[package] = version(package)
        except PackageNotFoundError:
            pass
    identity = {
        "source_sha256": digest(source),
        "contract_sha256": digest(json.dumps(data, sort_keys=True)),
        "language": suffix,
        "symbol": name,
        "model": "ordered-int-v1",
    }
    return {
        "schema": "codecompass.verification.v1",
        **identity,
        "identity": digest(json.dumps(identity, sort_keys=True)),
        "versions": versions,
        "status": state,
        "timeout_ms_per_query": timeout,
        "contract": data,
        "rules": [asdict(p) for p in parts],
        "paths": paths,
        "tests": samples,
        "tools": evidence,
        "accepted": state == "unsat_model" and all(r["status"] in OK for r in evidence.values()),
        "scope": "integer model under requires; source translation, compiler and runtime are trusted",
    }


def graph(report, source, path):
    """Emit a separate, navigable CodeCompass evidence index, never mutate the repo index."""
    records = []

    def node(key, kind, title, body):
        records.append(
            dict(
                _provenance={"output_kind": "graph_nodes"},
                id=key,
                record_id=key,
                kind=kind,
                name=title,
                file=source.name,
                content=json.dumps(body, sort_keys=True)[:1800],
            )
        )

    def link(a, b, t):
        records.append(_graph_edge_record(a, b, t, 1.0))

    node(
        "subject",
        "function",
        report["symbol"],
        {k: report[k] for k in ("identity", "source_sha256", "language", "scope")},
    )
    node("contract", "contract", "requires / ensures", report["contract"])
    link("subject", "contract", "specified_by")
    node(
        "solver",
        "verification",
        report["status"],
        {"solver": "z3", "status": report["status"], "accepted": report["accepted"]},
    )
    link("contract", "solver", "checked_by")
    for row in report["paths"]:
        key = f"path:{row['path']}"
        node(key, "path", key, row)
        link("solver", key, "explores")
    for tool, result in report["tools"].items():
        node(tool, "verification", tool, {"status": result["status"], "scope": report["scope"]})
        link("contract", tool, "checked_by")
    for test in report["tests"]:
        key = f"test:{test['x']}"
        node(key, "test", key, test)
        relation = "example" if test["expected"] == test["model_result"] else "counterexample"
        if report["language"] == ".c" and not -(2**31) <= test["model_result"] < 2**31:
            relation = "overflow"
        link("subject", key, relation)
        for row in report["paths"]:
            for kind in ("reach", "violation", "overflow"):
                if row.get(kind, {}).get("x") == test["x"]:
                    link(f"path:{row['path']}", key, kind)
        for tool, result in report["tools"].items():
            if test["x"] in result["generated_inputs"]:
                link(tool, key, "generated")
    CodeCompassGraphStore(index_path=path).rebuild_from_output_records(
        records=records, manifest_hash=digest(json.dumps(report, sort_keys=True))
    )


def read(path):
    with path.open("rb") as f:
        raw = f.read(65537)
    if len(raw) > 65536:
        raise ValueError("input too large")
    return raw.decode("utf-8")


def _unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate key in input JSON")
        result[key] = value
    return result


def execute(args):
    if args.draft:
        if args.contract or args.tools or args.suggest or args.graph or args.tests or args.regressions:
            raise ValueError("draft mode only accepts a source")
        name, parts = parse(read(args.source), args.source.suffix)
        from .verify_repair import render

        rows = []
        for row in parts:
            when = row.condition().replace("(", "").replace(")", "") if row.op else None
            value = render([row], "py").split("return ")[-1].strip()
            rows.append({"when": when, "result": value})
        return {
            "schema": "codecompass.draft.v1",
            "symbol": name,
            "status": "review_required",
            "warning": "Observed behavior only. Check bounds and postconditions against independent requirements.",
            "proposal": {"version": 1, "requires": [-2147483648, 2147483647], "ensures": rows},
        }
    if not args.contract:
        raise ValueError("supply a reviewed contract or use --draft")
    targets = [p.resolve() for p in (args.graph, args.tests) if p]
    if args.regressions and args.regressions.resolve() in targets:
        raise ValueError("cannot overwrite regression input")
    if len(set(targets)) != len(targets) or set(targets) & {args.source.resolve(), args.contract.resolve()}:
        raise ValueError("choose distinct input and output paths")
    data = json.loads(read(args.contract), object_pairs_hook=_unique)
    source = read(args.source)
    regression = json.loads(read(args.regressions), object_pairs_hook=_unique) if args.regressions else None
    if args.regressions and regression is None:
        raise ValueError("missing regression data")
    report = verify(source, args.source.suffix, data, args.tools, args.timeout, regression)
    if args.suggest:
        from .verify_repair import suggest

        report["repair"] = suggest(report, source, args.source.suffix, args.tools, args.timeout)
    if args.graph:
        graph(report, args.source, args.graph)
    if args.tests:
        suite = {
            "schema": "codecompass.vectors.v1",
            "contract_sha256": report["contract_sha256"],
            "cases": [{"x": t["x"], "expected": t["expected"]} for t in report["tests"]],
        }
        args.tests.write_text(json.dumps(suite, indent=2) + "\n", encoding="utf-8")
    return report


def add_arguments(parser):
    parser.add_argument("source", type=Path)
    parser.add_argument("contract", type=Path, nargs="?")
    parser.add_argument("--draft", action="store_true", help="emit unreviewed behavior, without verifying")
    parser.add_argument("--regressions", type=Path, help="replay vectors from an earlier check")
    parser.add_argument("--suggest", action="store_true", help="try one model edit and recheck without changing source")
    parser.add_argument("--tools", nargs="+", choices=TOOLS, default=[])
    parser.add_argument("--timeout", type=int, default=2000, help="Z3 milliseconds per query")
    parser.add_argument("--graph", type=Path, help="output standalone evidence index")
    parser.add_argument("--tests", type=Path, help="output portable regression vectors")
    parser.add_argument("--pretty", action="store_true")
