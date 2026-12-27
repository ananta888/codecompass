"""Measure slice graph integrity and optional ranked retrieval, without executing repository code."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
from collections import Counter
from pathlib import Path
from statistics import mean

from ananta_codecompass.graph_store import CodeCompassGraphStore
from ananta_contracts.codecompass_graph_limits import MAX_CODECOMPASS_GRAPH_ARTIFACT_BYTES

from .manifest import manifest_payload, read_repository_file, scan_repository
from .python_symbols import build_python_symbol_index
from .query_service import SliceQueryService

SCHEMA = "codecompass.quality.v1"
K = 5
HIGH = {"top1", "hit_at_5", "mrr_at_5", "ambiguous_recall", "ambiguous_complete", "negative_empty"}
LOW = {"unresolved_rate", "ambiguous_name_rate"}
MAX_BYTES = MAX_CODECOMPASS_GRAPH_ARTIFACT_BYTES
MAX_CASES = 1000


def _read(path, limit=MAX_BYTES):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
        raise ValueError(f"invalid or oversized artifact: {path.name}")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError(f"oversized artifact: {path.name}")
    return raw


def _rate(n, total):
    return round(n / total, 5) if total else None


def _scan(root, snapshot, metrics, issue):
    python = {}
    lengths = {}
    for entry in snapshot.files:
        raw, reason = read_repository_file(root, entry.path)
        if raw is None or hashlib.sha256(raw).hexdigest() != entry.sha256:
            issue("changed_during_check", entry.path, reason=reason)
            continue
        lengths[entry.path] = len(raw.splitlines())
        if entry.language == "python":
            python[entry.path] = raw.decode("utf-8")
    index = build_python_symbol_index(python)
    calls = sum(bool(site.source_symbol_id) for mod in index.modules_by_file.values() for site in mod.call_sites)
    metrics.update(
        python_call_sites=calls,
        unresolved_calls=index.unresolved_call_sites,
        unresolved_rate=_rate(index.unresolved_call_sites, calls),
        parse_errors=len(index.parse_errors),
    )
    for module in index.modules_by_file.values():
        if module.parse_error:
            issue("parse_error", module.file)
    return lengths, index


def _analysis(archived, metrics, issue):
    summary = archived.get("analysis") or {}
    adapters = summary.get("polyglot") or {}
    metrics["adapter_unresolved_calls"] = adapters.get("unresolved_call_sites")
    metrics["adapter_parse_errors"] = len(adapters.get("parse_errors", []))
    if metrics["adapter_parse_errors"] or len(summary.get("parse_errors", [])) > metrics["parse_errors"]:
        issue("adapter_parse_error", "parser reported invalid or unsupported source")
    counts = Counter(x["kind"] for x in adapters.get("contract_issues", []))
    full = adapters.get("contract_issue_counts", counts)
    if (
        any(type(v) is not int or v < 0 for v in full.values())
        or sum(full.values()) != adapters.get("contract_issue_count", sum(counts.values()))
        or any(full.get(k, 0) < v for k, v in counts.items())
    ):
        issue("incomplete_contract_diagnostics", "missing or inconsistent contract counts")
    for kind in ("invalid_bridge", "ambiguous_route", "unresolved_route"):
        metrics[kind] = full.get(kind, 0)
        if metrics[kind] and kind != "unresolved_route":
            issue(kind, "contract cannot be resolved uniquely", count=metrics[kind])
    for kind in ("http_calls", "bridge_calls"):
        if kind in adapters and adapters[kind] != metrics[kind]:
            issue("contract_count_mismatch", kind)


def _graph(graph, snapshot, lengths, python_index, metrics, issue):
    python_ids = {s.symbol_id: s for m in python_index.modules_by_file.values() for s in m.symbols}
    expected_calls = {
        (edge.source_symbol_id, edge.target_symbol_id)
        for edges in python_index.call_edges_by_file.values()
        for edge in edges
        if edge.source_symbol_id != edge.target_symbol_id
    }
    actual_calls = set()
    files = {f.path: f for f in snapshot.files}
    nodes = {}
    semantics = {}
    names = Counter()
    for node in graph["nodes"]:
        key, path = node["id"], node["file"]
        if not key or key in nodes:
            issue("duplicate_node", key)
        nodes[key] = path
        if path not in files:
            issue("unknown_file", key)
        elif node["kind"] == "file":
            if key != "file:" + path or node.get("source_record", {}).get("sha256") != files[path].sha256:
                issue("file_identity", path)
    for path in files:
        if nodes.get("file:" + path) != path:
            issue("missing_file", path)
    for symbol in graph["semantic_nodes"]:
        key, path = symbol["id"], symbol["file"]
        if key in semantics or nodes.get(key) != path:
            issue("symbol_identity", key)
        semantics[key] = path
        names[(symbol["language"], symbol["symbol"])] += 1
        provenance = symbol.get("provenance") or {}
        if provenance.get("manifest_hash") != snapshot.manifest_hash or provenance.get("file", path) != path:
            issue("symbol_provenance", key)
        start = provenance.get("line_start", (symbol.get("attributes") or {}).get("line_start"))
        end = provenance.get("line_end", (symbol.get("attributes") or {}).get("line_end", start))
        if type(start) is not int or type(end) is not int or not 1 <= start <= end <= lengths.get(path, 0):
            issue("symbol_range", key)
        if key in python_ids:
            expected = python_ids[key]
            if (start, end, path, symbol["symbol"]) != (
                expected.line_start,
                expected.line_end,
                expected.file,
                expected.name,
            ):
                issue("python_symbol_mismatch", key)
    for key in sorted(python_ids.keys() - semantics.keys()):
        issue("missing_python_symbol", key)
    linked = set()
    cross = 0
    types = Counter()
    dangling = 0
    for layer in ("edges", "semantic_edges"):
        seen = set()
        for edge in graph[layer]:
            start, end, kind = edge["source_id"], edge["target_id"], edge["edge_type"]
            edge_id = edge.get("edge_id")
            if not edge_id or edge_id in seen:
                issue("edge_identity", edge_id)
            seen.add(edge_id)
            if (edge.get("provenance") or {}).get("manifest_hash") != snapshot.manifest_hash:
                issue("edge_provenance", edge_id)
            if start not in nodes or end not in nodes:
                dangling += 1
                issue("dangling_edge", edge_id)
                continue
            confidence = edge.get("confidence")
            if type(confidence) not in (int, float) or not 0 <= confidence <= 1:
                issue("edge_confidence", edge_id)
            if layer == "semantic_edges":
                continue
            types[kind] += 1
            if kind == "calls_probable_target" and start in python_ids:
                actual_calls.add((start, end))
            if nodes[start] in files and nodes[end] in files:
                cross += int(files[nodes[start]].language != files[nodes[end]].language)
            if kind == "contains":
                if start != "file:" + nodes[end]:
                    issue("invalid_container", edge_id)
                linked.add(end)
            if kind in {"calls_probable_target", "references"} and edge.get("heuristic") is not True:
                issue("unmarked_heuristic", edge_id)
    for start, end in sorted(actual_calls ^ expected_calls):
        issue("python_call_mismatch", start + " -> " + end)
    for key in sorted(semantics.keys() - linked):
        issue("missing_container", key)
    collisions = sum(n > 1 for n in names.values())
    metrics.update(
        nodes=len(nodes),
        symbols=len(semantics),
        edges=len(graph["edges"]),
        semantic_edges=len(graph["semantic_edges"]),
        dangling_edges=dangling,
        ambiguous_names=collisions,
        distinct_names=len(names),
        ambiguous_name_rate=_rate(collisions, len(names)),
        cross_language_edges=cross,
        http_calls=types["http_calls"],
        bridge_calls=types["bridge_calls"],
        edge_types=dict(sorted(types.items())),
    )


def _cases(path, files):
    raw = _read(path, 2 * 1024 * 1024)
    if Path(path).suffix.lower() == ".tsv":
        payload = list(csv.DictReader(io.StringIO(raw.decode("utf-8")), delimiter="\t"))
    else:
        payload = json.loads(raw)
    config = payload if isinstance(payload, dict) else {}
    cases = config.get("cases", payload)
    if not isinstance(cases, list) or not 1 <= len(cases) <= MAX_CASES:
        raise ValueError("invalid case count")
    rows = []
    seen = set()
    for case in cases:
        key, question, paths = case["id"], case["query"], case["paths"]
        if not isinstance(key, str) or not key or key in seen or len(key) > 160:
            raise ValueError("invalid or duplicate case ID")
        if not isinstance(question, str) or not question.strip() or len(question) > 4096:
            raise ValueError("invalid question")
        seen.add(key)
        if isinstance(paths, str):
            paths = [] if paths == "-" else paths.split("|")
        if not isinstance(paths, list) or len(paths) != len(set(paths)) or len(paths) > K or set(paths) - files:
            raise ValueError(f"invalid target paths for {key}")
        rows.append((key, question, set(paths)))
    return rows, hashlib.sha256(raw).hexdigest(), config.get("thresholds", {})


def _retrieval(service, rows, report, issue):
    scores = {key: [] for key in HIGH}
    for key, question, wanted in rows:
        result = service.query(question, limit=K)
        hits = [entry["path"] for entry in result["results"]]
        if set(result.get("warnings", [])) & {"source_changed_reindex", "legacy_index_reindex"}:
            issue("unverified_query_source", key)
        if len(hits) > K or len(set(hits)) != len(hits) or result["manifest_hash"] != report["manifest_hash"]:
            issue("query_contract", key)
        if not wanted:
            scores["negative_empty"].append(int(not hits))
        elif len(wanted) > 1:
            found = len(wanted.intersection(hits))
            scores["ambiguous_recall"].append(found / len(wanted))
            scores["ambiguous_complete"].append(int(found == len(wanted)))
        else:
            rank = next((i for i, p in enumerate(hits, 1) if p in wanted), 0)
            scores["top1"].append(int(rank == 1))
            scores["hit_at_5"].append(int(bool(rank)))
            scores["mrr_at_5"].append(1 / rank if rank else 0)
        report["results"].append({"id": key, "paths": hits, "missing": sorted(wanted - set(hits))})
    report["metrics"].update({key: round(mean(v), 5) if v else None for key, v in sorted(scores.items())})
    report["metrics"].update(
        positive_cases=len(scores["top1"]),
        ambiguous_cases=len(scores["ambiguous_recall"]),
        negative_cases=len(scores["negative_empty"]),
    )


def _compare(report, limits, issue, origin):
    if not isinstance(limits, dict):
        raise ValueError("invalid thresholds")
    for key, limit in sorted(limits.items()):
        if key not in HIGH | LOW or type(limit) not in (int, float) or not math.isfinite(limit) or not 0 <= limit <= 1:
            raise ValueError("invalid quality threshold")
        observed = report["metrics"].get(key)
        if observed is None or (observed < limit if key in HIGH else observed > limit):
            issue(origin, key, required=limit, observed=observed)


def _baseline(path, report, issue):
    prior = json.loads(_read(path))
    if prior.get("k") != K or prior.get("questions_sha256") != report["questions_sha256"]:
        issue("baseline_mismatch", "questions or rank limit")
        return
    if prior.get("schema") == SCHEMA:
        if prior.get("passed") is not True:
            raise ValueError("baseline must have passed")
        limits = {k: v for k, v in prior["metrics"].items() if k in HIGH | LOW and v is not None}
        previous = prior["manifest_hash"]
    else:
        stats = prior["stats"]
        previous = prior["manifest"]
        limits = dict(
            top1=stats["SFQ"]["top1"],
            hit_at_5=stats["SFQ"]["hit"],
            mrr_at_5=stats["SFQ"]["rr"],
            ambiguous_recall=stats["A"]["recall"],
            ambiguous_complete=stats["A"]["complete"],
            negative_empty=stats["N"]["empty"],
        )
        if previous != report["manifest_hash"]:
            issue("baseline_mismatch", "frozen corpus differs")
    if not limits:
        raise ValueError("baseline has no measured rates")
    report["baseline_manifest_hash"] = previous
    report["comparison"] = limits
    _compare(report, limits, issue, "regression")


def assess(repo_root, index_path, *, cases=None, baseline=None, manifest_path=None):
    """Fail closed on stale evidence or invalid gates. No model calls, writes or repository imports."""
    root, index = Path(repo_root), Path(index_path)
    manifest = Path(manifest_path) if manifest_path else index.with_suffix(".manifest.json")
    metrics = {}
    report = dict(
        schema=SCHEMA,
        passed=False,
        k=K,
        metrics=metrics,
        issues=[],
        issue_count=0,
        results=[],
        manifest_hash=None,
        questions_sha256=None,
    )

    def issue(code, detail, **kwargs):
        report["issue_count"] += 1
        if len(report["issues"]) < 50:
            report["issues"].append(dict(code=code, detail=str(detail)[:240], **kwargs))

    try:
        archived = json.loads(_read(manifest))
        snapshot = scan_repository(root, exclude_paths=(index, manifest, index.with_suffix(".analysis-cache.json")))
        report["manifest_hash"] = snapshot.manifest_hash
        graph = CodeCompassGraphStore(index_path=index, max_artifact_bytes=MAX_BYTES).load()
        current = manifest_payload(snapshot)
        metrics.update(files=snapshot.file_count, skipped=len(snapshot.skipped))
        if archived.get("schema") != current["schema"] or archived.get("file_count") != len(archived["files"]):
            issue("manifest_invalid", "schema or count")
        expected = {f["path"]: f for f in archived["files"]}
        actual = {f["path"]: f for f in current["files"]}
        stale = sorted(p for p in expected.keys() | actual.keys() if expected.get(p) != actual.get(p))
        metrics["stale_files"] = len(stale)
        if stale or archived["files"] != current["files"]:
            issue("stale_files", "manifest entries differ", paths=stale[:10])
        if (
            archived["manifest_hash"] != snapshot.manifest_hash
            or graph["state"].get("manifest_hash") != snapshot.manifest_hash
        ):
            issue("manifest_mismatch", "snapshot, manifest and index must agree")
        if not report["issues"]:
            lengths, python_index = _scan(root, snapshot, metrics, issue)
            _graph(graph, snapshot, lengths, python_index, metrics, issue)
            _analysis(archived, metrics, issue)
        if cases is not None and not report["issues"]:
            rows, report["questions_sha256"], thresholds = _cases(cases, actual.keys())
            _retrieval(SliceQueryService(repo_root=root, index_path=index), rows, report, issue)
            _compare(report, thresholds, issue, "threshold")
        if baseline is not None and not report["issues"]:
            _baseline(baseline, report, issue)
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        RuntimeError,
        IndexError,
        AttributeError,
        OverflowError,
        csv.Error,
    ) as exc:
        issue("invalid_input", str(exc))
    report["passed"] = report["issue_count"] == 0
    return report
