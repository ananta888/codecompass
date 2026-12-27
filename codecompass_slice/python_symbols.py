"""AST-based Python symbol extraction for the CodeCompass vertical slice.

The module owns one responsibility: turning Python source text into a
deterministic symbol/call-site model that ``codecompass_slice.records`` maps
onto CodeCompass kernel output records. Call resolution is a deliberately
bounded, name-based heuristic — every resolved call edge is typed
``calls_probable_target`` (the kernel's heuristic edge type) and never sold as
hard truth.
"""

from __future__ import annotations

import ast
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import PurePosixPath

PYTHON_LANGUAGE = "python"
CALLS_EDGE_TYPE = "calls_probable_target"
CHILD_OF_TYPE_EDGE_TYPE = "child_of_type"
CALL_EDGE_CONFIDENCE = 0.6
SIGNATURE_MAX_CHARS = 200
SUMMARY_MAX_CHARS = 200
MAX_SYMBOLS_PER_MODULE = 2_000
MAX_CALL_SITES_PER_MODULE = 5_000

_SYMBOL_DEF_NODES = (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


@dataclass(frozen=True, slots=True)
class PythonSymbol:
    """One top-level class/function or class method in a module."""

    symbol_id: str
    name: str
    kind: str
    qualified_name: str
    file: str
    module: str
    line_start: int
    line_end: int
    signature: str
    summary: str


@dataclass(frozen=True, slots=True)
class PythonImport:
    """One import statement with its local binding names."""

    raw_module: str
    from_module: str | None
    names: tuple[tuple[str, str], ...]
    line: int


@dataclass(frozen=True, slots=True)
class PythonCallSite:
    """One call site inside a module, bound to its enclosing slice symbol."""

    source_symbol_id: str
    name: str | None
    base: str | None
    attr: str | None
    line: int
    shadowed: bool = False


@dataclass(frozen=True, slots=True)
class PythonCallEdge:
    """One heuristic call edge between two slice symbols."""

    source_symbol_id: str
    target_symbol_id: str
    resolved_via: str
    line: int


@dataclass(frozen=True, slots=True)
class PythonModuleAnalysis:
    """Deterministic analysis result for one Python file."""

    file: str
    module: str
    symbols: tuple[PythonSymbol, ...]
    imports: tuple[PythonImport, ...]
    call_sites: tuple[PythonCallSite, ...]
    parse_error: str | None = None


@dataclass(frozen=True, slots=True)
class PythonSymbolIndex:
    """Cross-module symbol index over all analyzed Python sources."""

    modules_by_file: Mapping[str, PythonModuleAnalysis]
    module_to_file: Mapping[str, str]
    call_edges_by_file: Mapping[str, tuple[PythonCallEdge, ...]]
    unresolved_call_sites: int
    parse_errors: tuple[str, ...]


def symbol_id_for(file: str, qualified_name: str) -> str:
    """Deterministic slice symbol identity: ``py:<file>::<qualified>``."""
    return f"py:{file}::{qualified_name}"


def module_name_for_path(file: str) -> str:
    """Map a repository-relative Python path to its dotted module name."""
    parts = list(PurePosixPath(file).with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def build_python_symbol_index(sources: Mapping[str, str]) -> PythonSymbolIndex:
    """Analyze every Python source and resolve cross-module call edges.

    ``sources`` maps repository-relative POSIX paths to source text. Analysis
    is single-threaded and order-stable: modules are processed in sorted path
    order and all emitted tuples are sorted, so the same tree always yields
    the same index.
    """
    modules: dict[str, PythonModuleAnalysis] = {}
    for file in sorted(sources):
        modules[file] = _analyze_module(file=file, source=sources[file])

    return link_python_modules(modules)


def link_python_modules(modules: Mapping[str, PythonModuleAnalysis]) -> PythonSymbolIndex:
    """Rebuild cross-module bindings even when the caller's own source did not change."""
    module_to_file: dict[str, str] = {}
    for file in sorted(modules):
        module_to_file.setdefault(modules[file].module, file)

    resolver = _Resolver(modules)
    call_edges_by_file: dict[str, tuple[PythonCallEdge, ...]] = {}
    unresolved = 0
    for file in sorted(modules):
        edges, missed = _resolve_module_calls(module=modules[file], resolver=resolver)
        call_edges_by_file[file] = edges
        unresolved += missed

    parse_errors = tuple(
        sorted(f"{analysis.file}: {analysis.parse_error}" for analysis in modules.values() if analysis.parse_error)
    )
    return PythonSymbolIndex(
        modules_by_file=modules,
        module_to_file=module_to_file,
        call_edges_by_file=call_edges_by_file,
        unresolved_call_sites=unresolved,
        parse_errors=parse_errors,
    )


def _analyze_module(*, file: str, source: str) -> PythonModuleAnalysis:
    module = module_name_for_path(file)
    try:
        tree = ast.parse(source, filename=file)
    except SyntaxError as exc:
        return PythonModuleAnalysis(
            file=file,
            module=module,
            symbols=(),
            imports=(),
            call_sites=(),
            parse_error=f"syntax_error:{exc.msg}@line{exc.lineno}",
        )

    lines = source.splitlines()
    symbols, symbol_by_def_id = _collect_symbols(tree=tree, file=file, module=module, lines=lines)
    imports = _collect_imports(tree=tree)
    call_sites = _collect_call_sites(tree=tree, symbol_by_def_id=symbol_by_def_id)
    return PythonModuleAnalysis(
        file=file,
        module=module,
        symbols=symbols,
        imports=imports,
        call_sites=call_sites,
    )


def _collect_symbols(
    *,
    tree: ast.Module,
    file: str,
    module: str,
    lines: list[str],
) -> tuple[tuple[PythonSymbol, ...], dict[int, PythonSymbol]]:
    """Collect top-level classes/functions plus methods of top-level classes."""
    collected: list[PythonSymbol] = []
    symbol_by_def_id: dict[int, PythonSymbol] = {}
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            class_symbol = _make_symbol(
                node=node,
                kind="class",
                qualified_name=node.name,
                file=file,
                module=module,
                lines=lines,
            )
            collected.append(class_symbol)
            symbol_by_def_id[id(node)] = class_symbol
            for child in node.body:
                if isinstance(child, _SYMBOL_DEF_NODES):
                    method_symbol = _make_symbol(
                        node=child,
                        kind="method",
                        qualified_name=f"{node.name}.{child.name}",
                        file=file,
                        module=module,
                        lines=lines,
                    )
                    collected.append(method_symbol)
                    symbol_by_def_id[id(child)] = method_symbol
        elif isinstance(node, _SYMBOL_DEF_NODES):
            function_symbol = _make_symbol(
                node=node,
                kind="function",
                qualified_name=node.name,
                file=file,
                module=module,
                lines=lines,
            )
            collected.append(function_symbol)
            symbol_by_def_id[id(node)] = function_symbol
    # Local helpers are addressable inside their lexical parent only.
    for scope in ast.walk(tree):
        owner = symbol_by_def_id.get(id(scope))
        if not owner or not isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for child in scope.body:
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                helper = _make_symbol(
                    node=child,
                    kind="local_function",
                    qualified_name=f"{owner.qualified_name}.<locals>.{child.name}",
                    file=file,
                    module=module,
                    lines=lines,
                )
                collected.append(helper)
                symbol_by_def_id[id(child)] = helper
    collected.sort(key=lambda symbol: (symbol.line_start, symbol.qualified_name))
    if len(collected) > MAX_SYMBOLS_PER_MODULE:
        collected = collected[:MAX_SYMBOLS_PER_MODULE]
        retained_ids = {symbol.symbol_id for symbol in collected}
        symbol_by_def_id = {
            node_id: symbol for node_id, symbol in symbol_by_def_id.items() if symbol.symbol_id in retained_ids
        }
    return tuple(collected), symbol_by_def_id


def _make_symbol(
    *,
    node: ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef,
    kind: str,
    qualified_name: str,
    file: str,
    module: str,
    lines: list[str],
) -> PythonSymbol:
    line_start = int(getattr(node, "lineno", 0) or 0)
    line_end = int(getattr(node, "end_lineno", line_start) or line_start)
    signature = ""
    if 1 <= line_start <= len(lines):
        signature = lines[line_start - 1].strip()[:SIGNATURE_MAX_CHARS]
    summary = ""
    docstring = ast.get_docstring(node) or ""
    for raw_line in docstring.splitlines():
        candidate = raw_line.strip()
        if candidate:
            summary = candidate[:SUMMARY_MAX_CHARS]
            break
    return PythonSymbol(
        symbol_id=symbol_id_for(file, qualified_name),
        name=qualified_name.rsplit(".", 1)[-1],
        kind=kind,
        qualified_name=qualified_name,
        file=file,
        module=module,
        line_start=line_start,
        line_end=max(line_start, line_end),
        signature=signature,
        summary=summary,
    )


def _collect_imports(*, tree: ast.Module) -> tuple[PythonImport, ...]:
    collected: list[PythonImport] = []
    for node in tree.body:
        if isinstance(node, ast.Import):
            collected.append(
                PythonImport(
                    raw_module=",".join(alias.name for alias in node.names),
                    from_module=None,
                    names=tuple((alias.name, alias.asname or alias.name) for alias in node.names),
                    line=int(node.lineno),
                )
            )
        elif isinstance(node, ast.ImportFrom):
            prefix = "." * int(node.level or 0)
            collected.append(
                PythonImport(
                    raw_module=f"{prefix}{node.module or ''}",
                    from_module=node.module,
                    names=tuple((alias.name, alias.asname or alias.name) for alias in node.names),
                    line=int(node.lineno),
                )
            )
    collected.sort(key=lambda item: (item.line, item.raw_module))
    return tuple(collected)


def _collect_call_sites(
    *,
    tree: ast.Module,
    symbol_by_def_id: dict[int, PythonSymbol],
) -> tuple[PythonCallSite, ...]:
    """Collect call sites with their enclosing slice symbol (if any)."""
    parent_map: dict[int, ast.AST] = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parent_map[id(child)] = parent

    parameters: dict[int, set[str]] = {}
    imported = {
        bound.split(".")[0]
        for statement in tree.body
        if isinstance(statement, (ast.Import, ast.ImportFrom))
        for alias in statement.names
        for bound in [alias.asname or alias.name]
    }
    for scope in ast.walk(tree):
        if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            args = scope.args
            parameters[id(scope)] = {
                a.arg for a in (*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg) if a
            }
    call_sites: list[PythonCallSite] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name: str | None = None
        base: str | None = None
        attr: str | None = None
        if isinstance(func, ast.Name):
            name = func.id
        elif isinstance(func, ast.Attribute):
            parts = []
            cursor = func.value
            while isinstance(cursor, ast.Attribute):
                parts.append(cursor.attr)
                cursor = cursor.value
            if isinstance(cursor, ast.Name) and (not parts or cursor.id in imported):
                base = ".".join([cursor.id, *reversed(parts)])
                attr = func.attr
        if name is None and attr is None:
            continue
        source_symbol = _enclosing_symbol(node=node, parent_map=parent_map, symbol_by_def_id=symbol_by_def_id)
        root = (name or base or "").split(".")[0]
        scope = parent_map.get(id(node))
        shadowed = False
        while scope is not None:
            if root in parameters.get(id(scope), ()):
                shadowed = True
                break
            scope = parent_map.get(id(scope))
        call_sites.append(
            PythonCallSite(
                source_symbol_id=source_symbol.symbol_id if source_symbol else "",
                name=name,
                base=base,
                attr=attr,
                line=int(node.lineno),
                shadowed=shadowed,
            )
        )
    call_sites.sort(key=lambda site: (site.line, site.name or site.attr or ""))
    if len(call_sites) > MAX_CALL_SITES_PER_MODULE:
        call_sites = call_sites[:MAX_CALL_SITES_PER_MODULE]
    return tuple(call_sites)


def _enclosing_symbol(
    *,
    node: ast.AST,
    parent_map: dict[int, ast.AST],
    symbol_by_def_id: dict[int, PythonSymbol],
) -> PythonSymbol | None:
    current: ast.AST | None = node
    while current is not None:
        hit = symbol_by_def_id.get(id(current))
        if hit is not None:
            return hit
        current = parent_map.get(id(current))
    return None


def _from_path(module: PythonModuleAnalysis, imp: PythonImport) -> str | None:
    """Resolve relative dots against the importing file's containing package."""
    level = len(imp.raw_module) - len(imp.raw_module.lstrip("."))
    if not level:
        return imp.from_module
    package = PurePosixPath(module.file).parent.parts
    if level > len(package):
        return None
    return ".".join((*package[: len(package) - level + 1], *([imp.from_module] if imp.from_module else [])))


def _is_from(imp: PythonImport) -> bool:
    # "from . import helpers" has a null module in the Python AST.
    return imp.from_module is not None or imp.raw_module.startswith(".")


def graph_imports(index: PythonSymbolIndex) -> PythonSymbolIndex:
    """Give the existing graph writer one canonical path per scanned import.

    Keep raw imports and local aliases unchanged on the public analysis object.
    """
    normalized = {}
    for file, module in index.modules_by_file.items():
        imports = []
        for imp in module.imports:
            if _is_from(imp):
                parent = _from_path(module, imp)
                if parent is None:
                    continue
                paths = [
                    f"{parent}.{name}" if f"{parent}.{name}" in index.module_to_file else parent
                    for name, _ in imp.names
                ]
            else:
                paths = [name for name, _ in imp.names]
            for path in dict.fromkeys(paths):
                if path in index.module_to_file:
                    imports.append(replace(imp, raw_module=path))
        normalized[file] = replace(module, imports=tuple(imports))
    return replace(index, modules_by_file=normalized)


class _Resolver:
    """One shared lookup table per repository, with explicit bindings taking priority."""

    def __init__(self, modules: Mapping[str, PythonModuleAnalysis]):
        self.by_name: dict[str, list[str]] = {}
        self.top: dict[str, list[str]] = {}
        self.qualified: dict[str, list[str]] = {}
        self.helpers: dict[str, list[str]] = {}
        self.bindings: dict[str, dict[str, set[str | None]]] = {}
        for module in modules.values():
            bindings = self.bindings.setdefault(module.module, {})
            for symbol in module.symbols:
                if symbol.kind == "local_function":
                    self.helpers.setdefault(symbol.symbol_id, []).append(symbol.symbol_id)
                    continue
                self.by_name.setdefault(symbol.name, []).append(symbol.symbol_id)
                self.qualified.setdefault(f"{module.module}.{symbol.qualified_name}", []).append(symbol.symbol_id)
                if symbol.kind != "method":
                    self.top.setdefault(symbol.name, []).append(symbol.symbol_id)
            for imp in module.imports:
                for name, alias in imp.names:
                    if name == "*":
                        continue
                    if _is_from(imp):
                        parent = _from_path(module, imp)
                        target = f"{parent}.{name}" if parent else None
                    elif alias == name:
                        # import pkg.helpers binds pkg. import pkg.helpers as h binds h.
                        alias = target = name.split(".")[0]
                    else:
                        target = name
                    bindings.setdefault(alias, set()).add(target)

    def imported(self, path: str) -> str | None:
        """Follow bounded explicit re-exports, rejecting ambiguous and cyclic routes."""
        seen = set()
        for _ in range(16):
            if path in seen:
                return None
            seen.add(path)
            if path in self.qualified:
                return _unique(self.qualified[path])
            parts = path.split(".")
            for pos in range(len(parts) - 1, 0, -1):
                package = ".".join(parts[:pos])
                options = self.bindings.get(package, {}).get(parts[pos])
                if options:
                    if len(options) != 1 or None in options:
                        return None
                    target = next(iter(options))
                    path = ".".join([str(target), *parts[pos + 1 :]])
                    break
            else:
                return None
        return None

    def resolve(self, module: PythonModuleAnalysis, site: PythonCallSite) -> PythonCallEdge | None:
        root, _, suffix = (site.name or site.base or "").partition(".")
        options = self.bindings[module.module].get(root)
        local = f"{module.module}.{root}"
        target = None
        via = "global_unique"
        if site.shadowed and (options or site.name):
            return None
        if site.name:
            scope = site.source_symbol_id
            while scope:
                key = f"{scope}.<locals>.{site.name}"
                if key in self.helpers:
                    if len(self.helpers[key]) != 1:
                        return None
                    return PythonCallEdge(site.source_symbol_id, key, "lexical", site.line)
                scope = scope.rpartition(".<locals>.")[0]
        if options:
            if len(options) != 1 or None in options or local in self.qualified:
                return None
            path = ".".join(p for p in (next(iter(options)), suffix, site.attr) if p)
            target = self.imported(path)
            # Preserve the old label for historically unique direct imports.
            if not site.name or target != _unique(self.top.get(site.name)):
                via = "import"
        elif site.name:
            if local in self.qualified:
                target = _unique(self.qualified[local])
                via = "local"
            else:
                target = _unique(self.top.get(site.name))
        elif site.attr:
            if root in {"self", "cls"} and "." in site.source_symbol_id.rsplit("::", 1)[-1]:
                owner = site.source_symbol_id.rsplit("::", 1)[-1].split(".")[0]
                target = _unique(self.qualified.get(f"{module.module}.{owner}.{site.attr}"))
                via = "class_attribute"
            elif local in self.qualified:
                target = _unique(self.qualified.get(f"{local}.{site.attr}"))
                via = "class_attribute"
            elif not site.shadowed:
                target = _unique(self.by_name.get(site.attr))
        if not target:
            return None
        return PythonCallEdge(site.source_symbol_id, target, via, site.line)


def _resolve_module_calls(
    *,
    module: PythonModuleAnalysis,
    resolver: _Resolver,
) -> tuple[tuple[PythonCallEdge, ...], int]:
    edges: dict[tuple[str, str], PythonCallEdge] = {}
    unresolved = 0
    for site in module.call_sites:
        if not site.source_symbol_id:
            continue
        resolved = resolver.resolve(module, site)
        if resolved is None:
            unresolved += 1
            continue
        edges.setdefault((site.source_symbol_id, resolved.target_symbol_id), resolved)
    ordered = tuple(sorted(edges.values(), key=lambda edge: (edge.line, edge.source_symbol_id, edge.target_symbol_id)))
    return ordered, unresolved


def _unique(values: list[str] | None) -> str | None:
    if not values:
        return None
    ordered = sorted(set(values))
    if len(ordered) != 1:
        return None
    return ordered[0]
