"""Conservative project-local linker for the optional syntax adapters."""

from __future__ import annotations

import posixpath
from collections import defaultdict

from ..records import _graph_edge_record, file_node_id
from .parse import JS, LANGUAGES, C

_JS_EXTENSIONS = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".mts", ".cjs", ".cts")
_TYPES = {"class", "interface", "struct", "enum", "record", "object"}
_CALLABLE = {"function", "method", "constructor", "class", "record", "prototype"}


def _suffixes(path):
    parts = path.split("/")
    return ("/".join(parts[i:]) for i in range(len(parts)))


class _Project:
    def __init__(self, analyses):
        self.files = {p: v for p, v in sorted(analyses.items()) if v.get("language") in LANGUAGES}
        self.by_id = {}
        self.by_name = defaultdict(list)
        self.java_types = defaultdict(set)
        self.java_packages = defaultdict(set)
        self.go_packages = defaultdict(set)
        self.go_paths = defaultdict(set)
        self.go_names = defaultdict(set)
        self.includes = defaultdict(set)
        self.c_definitions = defaultdict(list)
        self.bindings = set()
        self.aliases = defaultdict(set)
        for path, analysis in self.files.items():
            package = analysis["package"]
            lang = analysis["language"]
            if lang == "go":
                folder = posixpath.dirname(path)
                self.go_packages[folder, package].add(path)
                if not package.endswith("_test"):
                    self.go_names[folder].add(package)
                for tail in _suffixes(folder):
                    if tail:
                        self.go_paths[tail].add(folder)
            if lang in C:
                for suffix in _suffixes(path):
                    self.includes[suffix].add(path)
            if lang == "java":
                self.java_packages[package].add(path)
            for alias in analysis["aliases"]:
                self.aliases[path, alias["scope"], alias["name"]].add(alias["target"])
            for binding in analysis["bindings"]:
                self.bindings.add((path, binding["scope"], binding["name"]))
            for symbol in analysis["symbols"]:
                ident = symbol["id"]
                self.by_id[ident] = symbol
                q = symbol["qualified_name"]
                self.by_name[path, q].append(ident)
                if lang == "java" and symbol["kind"] in _TYPES and not symbol["owner"]:
                    self.java_types[(package + "." + q).lstrip(".")].add(path)
                if lang in C and symbol["kind"] in {"function", "method"}:
                    self.c_definitions[q].append((path, ident))
        self.imports = defaultdict(list)
        self.edges = set()
        self.import_problems = []
        for path, analysis in self.files.items():
            for imp in analysis["imports"]:
                targets, ambiguous = self.targets(path, imp)
                if ambiguous or not targets:
                    self.import_problems.append(
                        dict(
                            file=path,
                            line=imp["line"],
                            module=imp["module"],
                            reason="ambiguous" if ambiguous else "unresolved",
                        )
                    )
                for target in sorted(targets):
                    if target != path:
                        self.edges.add((path, target))
                self.imports[path].append((imp, targets, ambiguous))

    def targets(self, path, imp):
        lang = self.files[path]["language"]
        module = imp["module"]
        folder = posixpath.dirname(path)
        exact = posixpath.normpath(posixpath.join(folder, module))
        if lang in JS:
            if not module.startswith(("./", "../")):
                return set(), False
            if exact in self.files and self.files[exact]["language"] in JS:
                return {exact}, False
            stem, ext = posixpath.splitext(exact)
            choices = {exact + suffix for suffix in _JS_EXTENSIONS}
            if ext in {".js", ".jsx", ".mjs", ".cjs"}:
                choices.update(stem + suffix for suffix in _JS_EXTENSIONS)
            candidates = choices.intersection(self.files)
            if not candidates:
                candidates = {exact + "/index" + suffix for suffix in _JS_EXTENSIONS}.intersection(self.files)
            candidates = {p for p in candidates if self.files[p]["language"] in JS}
        elif lang in C:
            candidates = (
                {exact}
                if exact in self.files and self.files[exact]["language"] in C
                else self.includes.get(module, set())
            )
        elif lang == "java":
            if imp["bindings"] == {"*": ""}:
                return self.java_packages.get(module, set()), False
            candidates = self.java_types.get(module, set())
        elif lang == "go":
            for tail in _suffixes(module):
                folders = self.go_paths.get(tail, set())
                if folders:
                    if len(folders) > 1:
                        return set(), True
                    package_dir = next(iter(folders))
                    packages = self.go_names[package_dir]
                    if len(packages) != 1:
                        return set(), True
                    files = self.go_packages[package_dir, next(iter(packages))]
                    return {p for p in files if not p.endswith("_test.go")}, False
            return set(), False
        if len(candidates) > 1:
            return set(), True
        return candidates, False

    def lookup(self, path, q, call):
        symbols = [self.by_id[ident] for ident in self.by_name.get((path, q), ())]
        symbols = [s for s in symbols if s["kind"] in _CALLABLE and (s["arity"] is None or s["arity"] == call["arity"])]
        if self.files[path]["language"] in C and any(s["kind"] == "prototype" for s in symbols):
            # A header declaration may lead to one definition in a translation
            # unit that itself includes this header. Never choose by name alone.
            found = {s["id"] for s in symbols if s["kind"] != "prototype"}
            for file, ident in self.c_definitions[q]:
                if (file, path) in self.edges:
                    found.add(ident)
            if found:
                return found
        return {s["id"] for s in symbols}

    def from_import(self, path, scope, name, call):
        first, _, tail = name.partition(".")
        lang = self.files[path]["language"]
        candidates = set()
        ambiguous = False
        for imp, targets, problem in self.imports[path]:
            if imp["scope"] != scope:
                continue
            if lang in C:
                for target in targets:
                    candidates.update(self.lookup(target, name, call))
                ambiguous |= problem
                continue
            bindings = imp["bindings"]
            for alias, export in bindings.items():
                if alias and alias not in {first, "*", "."}:
                    continue
                ambiguous |= problem
                for target in targets:
                    other = self.files[target]
                    if lang == "go":
                        if alias == "_" or (not alias and first != other["package"]):
                            continue
                        q = name if alias == "." else tail
                        if not q or not q[0].isupper():
                            continue
                    elif lang == "java":
                        cls = imp["module"].split(".")[-1]
                        q = cls + "." + name if export == "*" else cls + "." + export if export else name
                    else:
                        public = export
                        rest = tail
                        if export == "*":
                            public, _, rest = tail.partition(".")
                            public = public or "default"
                        actual = other["exports"].get(public)
                        if not actual:
                            continue
                        q = actual + ("." + rest if rest else "")
                    candidates.update(self.lookup(target, q, call))
        return candidates, ambiguous

    def resolve(self, path, call):
        name = call["name"]
        if not name:
            return set(), "dynamic"
        source = self.files[path]
        lang = source["language"]
        scope = call["caller"]
        first, _, tail = name.partition(".")
        while True:
            owner = self.by_id.get(scope)
            if owner:
                q = owner["qualified_name"]
                if first == "this" and lang == "cpp" and owner["kind"] == "function" and "." in q:
                    method = q.rpartition(".")[0] + "." + tail
                    hits = self.lookup(path, method, call)
                    if hits:
                        return hits, "receiver"
                    hits, problem = self.from_import(path, None, method, call)
                    return (set(), "ambiguous") if problem else (hits, "receiver")
                if first == "this" and lang != "go" and owner["kind"] in _TYPES:
                    return self.lookup(path, q + "." + tail, call), "receiver"
                if lang == "go" and first == owner["receiver"]:
                    method = q.rpartition(".")[0] + "." + tail
                    return self.go_local(path, method, call), "receiver"
            if (path, scope, first) in self.bindings:
                return set(), "shadowed"
            aliases = self.aliases.get((path, scope, first), set())
            visited = set()
            while aliases:
                if len(aliases) > 1 or first in visited:
                    return set(), "ambiguous"
                visited.add(first)
                name = next(iter(aliases)) + ("." + tail if tail else "")
                first, _, tail = name.partition(".")
                if (path, scope, first) in self.bindings:
                    return set(), "shadowed"
                aliases = self.aliases.get((path, scope, first), set())
            if owner:
                if lang not in JS or owner["kind"] not in _TYPES:
                    hits = self.lookup(path, owner["qualified_name"] + "." + name, call)
                    if hits:
                        return hits, "lexical"
            else:
                hits = self.go_local(path, name, call) if lang == "go" else self.lookup(path, name, call)
                if hits:
                    return hits, "local"
            hits, problem = self.from_import(path, scope, name, call)
            if problem:
                return set(), "ambiguous"
            if hits:
                return hits, "import"
            if not owner:
                break
            scope = owner["owner"]
        if lang == "java" and tail:
            hits = set()
            for other in self.java_packages[source["package"]]:
                hits.update(self.lookup(other, name, call))
            if hits:
                return hits, "package"
        return set(), "unresolved"

    def go_local(self, path, name, call):
        hits = set()
        for other in self.go_packages[posixpath.dirname(path), self.files[path]["package"]]:
            if not path.endswith("_test.go") and other.endswith("_test.go"):
                continue
            hits.update(self.lookup(other, name, call))
        return hits


def _node_records(path, lang, symbol):
    ident = symbol["id"]
    kind = symbol["kind"]
    details = {k: symbol[k] for k in ("line_start", "line_end", "byte_start", "byte_end")}
    yield {
        "_provenance": {"output_kind": "graph_nodes"},
        "id": ident,
        "record_id": ident,
        "kind": kind,
        "name": symbol["name"],
        "file": path,
        "content": symbol["signature"],
    }
    yield {
        "_provenance": {"output_kind": "semantic_nodes"},
        "id": ident,
        "kind": "code_symbol",
        "semantic_kind": kind,
        "symbol": symbol["name"],
        "file": path,
        "language": lang,
        "attributes": dict(details, qualified_name=symbol["qualified_name"], signature=symbol["signature"]),
        "provenance": dict(details, file=path, language=lang, symbol=symbol["name"]),
    }
    yield _graph_edge_record(file_node_id(path), ident, "contains", 1.0)


def _semantic_edge(source, target, kind, confidence, path, **attrs):
    return {
        "_provenance": {"output_kind": "semantic_edges"},
        "source": source,
        "target": target,
        "edge_type": kind,
        "confidence": confidence,
        "attributes": dict(attrs, file=path),
        "provenance": {"file": path},
    }


def link(analyses):
    """Link a complete set of parsed files, including reused JSON analyses."""
    project = _Project(analyses)
    records = []
    unresolved = []
    errors = []
    edges = set()
    for path, analysis in project.files.items():
        errors.extend(analysis["parse_errors"])
        for symbol in analysis["symbols"]:
            records.extend(_node_records(path, analysis["language"], symbol))
            if parent := symbol["owner"]:
                child = symbol["id"]
                records.append(_graph_edge_record(parent, child, "child_of_type", 1.0))
                records.append(_semantic_edge(parent, child, "child_of_type", 1.0, path, line=symbol["line_start"]))
    for src, dst in sorted(project.edges):
        records.append(_graph_edge_record(file_node_id(src), file_node_id(dst), "imports", 1.0))
    for path, analysis in project.files.items():
        for call in analysis["calls"]:
            targets, via = project.resolve(path, call)
            if len(targets) != 1:
                unresolved.append(dict(call, file=path, reason="ambiguous" if len(targets) > 1 else via))
                continue
            source = call["caller"] or file_node_id(path)
            target = next(iter(targets))
            if source == target:
                continue
            if (source, target) not in edges:
                records.append(_graph_edge_record(source, target, "calls_probable_target", 0.75, heuristic=True))
                edges.add((source, target))
            if call["caller"]:
                records.append(
                    _semantic_edge(
                        source,
                        target,
                        "calls_probable_target",
                        0.75,
                        path,
                        heuristic=True,
                        resolved_via=via,
                        line=call["line"],
                        byte_start=call["byte_start"],
                        byte_end=call["byte_end"],
                    )
                )
    return records, dict(
        symbol_count=len(project.by_id),
        call_edge_count=len(edges),
        unresolved_call_sites=len(unresolved),
        parse_errors=errors,
        unresolved=unresolved,
        import_problems=project.import_problems,
        import_edge_count=len(project.edges),
    )
