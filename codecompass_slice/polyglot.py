"""Combine independently parsed modules using concrete, reviewable interface evidence."""

from __future__ import annotations

import ast
import json
import re
from collections import Counter, defaultdict
from importlib.metadata import PackageNotFoundError, version

from .records import _graph_edge_record

LANGUAGES = frozenset({"python", "bridge", "javascript", "typescript", "java", "c", "cpp", "go"})
VERBS = frozenset({"GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"})


def _version(name):
    try:
        return version(name)
    except PackageNotFoundError:
        return "absent"


PARSER_VERSION = "contracts-4:" + ",".join(
    _version("tree-sitter" + suffix) for suffix in ("", "-javascript", "-typescript", "-java", "-c", "-cpp", "-go")
)


def _route(value):
    # Reject dynamic, remote and templated targets. Do not retain URL queries or credentials.
    if not isinstance(value, str):
        return None
    path = value.partition("?")[0].partition("#")[0]
    return path if re.fullmatch(r"/(?!/)[A-Za-z0-9._~%/-]{0,512}", path) else None


def _literal(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _python_routes(source):
    if "@" not in source:
        return []
    try:
        module = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        return []
    routes = []
    for fn in module.body:
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for dec in fn.decorator_list:
            if not isinstance(dec, ast.Call) or not isinstance(dec.func, ast.Attribute) or not dec.args:
                continue
            path = _route(_literal(dec.args[0]))
            if not path:
                continue
            method = dec.func.attr.upper()
            if method in {"ROUTE", "API_ROUTE"}:
                opts = {k.arg: k.value for k in dec.keywords}
                if None in opts:
                    continue
                methods = opts.get("methods")
                verbs = (
                    ["GET"]
                    if methods is None
                    else ([_literal(v) for v in methods.elts] if isinstance(methods, (ast.List, ast.Tuple)) else [])
                )
            else:
                verbs = [method]
            for verb in verbs:
                if verb in VERBS:
                    routes.append(dict(verb=verb, path=path, symbol=fn.name, line=dec.lineno))
    return routes


def _contracts(source):
    try:
        data = json.loads(source)
    except (ValueError, RecursionError) as exc:
        raise ValueError("invalid codecompass.bridges.json") from exc
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("links"), list):
        raise ValueError("expected codecompass.bridges.json version 1 and links")
    for item in data["links"]:
        if not isinstance(item, dict) or not isinstance(item.get("contract"), str) or not item["contract"].strip():
            raise ValueError("each bridge requires a contract label")
        for side in ("from", "to"):
            ref = item.get(side)
            if not isinstance(ref, dict) or not all(isinstance(ref.get(k), str) and ref[k] for k in ("file", "symbol")):
                raise ValueError("bridge endpoints require file and qualified symbol")
    return data["links"]


def _requests(analysis, source):
    raw = source.encode()
    for call in analysis.get("calls", []):
        name = call["name"]
        if not call.get("caller") or name not in (
            "fetch",
            "window.fetch",
            "globalThis.fetch",
            "axios.get",
            "axios.post",
            "axios.delete",
            "axios.put",
            "axios.patch",
        ):
            continue
        expression = raw[call["byte_start"] : call["byte_end"]].decode()
        match = re.fullmatch(r"""[\w.]+\s*\(\s*(['"])([^'"\\]+)\1\s*(?:,\s*(.*?))?\s*\)""", expression, re.S)
        if not match:
            continue
        route = _route(match[2])
        if not route:
            continue
        method = name.split(".")[-1].upper()
        if method == "FETCH":
            method = "GET"
            options = match[3]
            if options:
                # A nonliteral object might override the HTTP method.
                literal = re.fullmatch(
                    r"""\{\s*(?:method|['"]method['"])\s*:\s*(['"])([A-Za-z]+)\1\s*,?\s*\}""", options
                )
                if not literal:
                    continue
                method = literal[2].upper()
        if method in VERBS:
            yield dict(verb=method, path=route, caller=call["caller"], line=call["line"])


def parse_file(path, language, source):
    if language == "python":
        return dict(path=path, language=language, routes=_python_routes(source))
    if language == "bridge":
        return dict(path=path, language=language, links=_contracts(source))
    from .adapters import parse_file as parse

    analysis = parse(path, language, source)
    if language in {"javascript", "typescript"}:
        analysis["requests"] = list(_requests(analysis, source))
    return analysis


def link(analyses, python_index=None, lean_records=()):
    foreign = {p: d for p, d in analyses.items() if d["language"] not in ("python", "bridge")}
    if foreign:
        from .adapters import link as combine

        records, stats = combine(foreign)
    else:
        records, stats = [], dict(symbol_count=0, call_edge_count=0, unresolved_call_sites=0, parse_errors=[])
    symbols = defaultdict(list)
    languages = {}

    def add(path, name, ident, language):
        symbols[(path, name)].append(ident)
        languages[ident] = language

    if python_index:
        for path, module in python_index.modules_by_file.items():
            for s in module.symbols:
                add(path, s.qualified_name, s.symbol_id, "python")
    for record in lean_records:
        if record.get("_provenance", {}).get("output_kind") == "semantic_nodes":
            add(record["file"], record["symbol"], record["id"], "lean")
    for path, mod in foreign.items():
        for s in mod["symbols"]:
            add(path, s["qualified_name"], s["id"], mod["language"])
    routes = defaultdict(list)
    requests = []
    declared = []
    for path, mod in sorted(analyses.items()):
        for endpoint in mod.get("routes", []):
            for ident in symbols[(path, endpoint["symbol"])]:
                routes[(endpoint["verb"], endpoint["path"])].append((ident, endpoint["line"]))
        requests.extend(mod.get("requests", []))
        declared.extend(mod.get("links", []))
    seen = set()
    issues = []

    def edge(src, dst, kind, contract, **metadata):
        identity = (src, dst, kind, contract)
        if identity in seen:
            return
        seen.add(identity)
        inferred = kind == "http_calls"
        row = _graph_edge_record(src, dst, kind, 0.7 if inferred else 1.0, heuristic=inferred)
        row.update(
            operation=contract,
            metrics=metadata,
            field="literal_route" if inferred else "declared",
        )
        records.append(row)

    for req in requests:
        key = (req["verb"], req["path"])
        matches = routes.get(key, [])
        if len(matches) == 1 and req["caller"] in languages:
            dst, line = matches[0]
            edge(req["caller"], dst, "http_calls", " ".join(key), source_line=req["line"], target_line=line)
        else:
            issues.append(
                dict(
                    kind="ambiguous_route" if matches else "unresolved_route",
                    source=req["caller"],
                    line=req["line"],
                    matches=len(matches),
                )
            )
    for i, entry in enumerate(declared):
        src, dst = (symbols[(entry[side]["file"], entry[side]["symbol"])] for side in ("from", "to"))
        if len(src) != 1 or len(dst) != 1 or languages[src[0]] == languages[dst[0]]:
            issues.append(dict(kind="invalid_bridge", index=i, sources=len(src), targets=len(dst)))
            continue
        edge(src[0], dst[0], "bridge_calls", entry["contract"][:200], declaration=i)
    stats.update(
        http_calls=sum(k[2] == "http_calls" for k in seen),
        bridge_calls=sum(k[2] == "bridge_calls" for k in seen),
        contract_issue_counts=dict(Counter(i["kind"] for i in issues)),
        contract_issues=issues[:100],
        contract_issue_count=len(issues),
    )
    stats["call_edge_count"] = stats.get("call_edge_count", 0) + len(seen)
    return records, stats
