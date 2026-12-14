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
from dataclasses import dataclass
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

    module_to_file: dict[str, str] = {}
    for file in sorted(modules):
        module_to_file.setdefault(modules[file].module, file)

    call_edges_by_file: dict[str, tuple[PythonCallEdge, ...]] = {}
    unresolved = 0
    for file in sorted(modules):
        edges, missed = _resolve_module_calls(module=modules[file], modules=modules)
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
        elif isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
            base = func.value.id
            attr = func.attr
        if name is None and attr is None:
            continue
        source_symbol = _enclosing_symbol(node=node, parent_map=parent_map, symbol_by_def_id=symbol_by_def_id)
        call_sites.append(
            PythonCallSite(
                source_symbol_id=source_symbol.symbol_id if source_symbol else "",
                name=name,
                base=base,
                attr=attr,
                line=int(node.lineno),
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


def _resolve_module_calls(
    *,
    module: PythonModuleAnalysis,
    modules: Mapping[str, PythonModuleAnalysis],
) -> tuple[tuple[PythonCallEdge, ...], int]:
    """Resolve one module's call sites against the cross-module symbol index."""
    by_name: dict[str, list[str]] = {}
    by_qualified: dict[str, list[str]] = {}
    for analysis in modules.values():
        for symbol in analysis.symbols:
            by_name.setdefault(symbol.name, []).append(symbol.symbol_id)
            by_qualified.setdefault(symbol.qualified_name, []).append(symbol.symbol_id)

    local_names: dict[str, list[str]] = {}
    local_classes: dict[str, tuple[str, str]] = {}
    for symbol in module.symbols:
        local_names.setdefault(symbol.name, []).append(symbol.symbol_id)
        if symbol.kind == "class":
            local_classes[symbol.name] = (symbol.file, symbol.qualified_name)

    edges: dict[tuple[str, str], PythonCallEdge] = {}
    unresolved = 0
    for site in module.call_sites:
        if not site.source_symbol_id:
            continue
        resolved = _resolve_call_site(
            site=site,
            by_name=by_name,
            by_qualified=by_qualified,
            local_names=local_names,
            local_classes=local_classes,
        )
        if resolved is None:
            unresolved += 1
            continue
        key = (site.source_symbol_id, resolved.target_symbol_id)
        if key not in edges:
            edges[key] = resolved
    ordered = tuple(sorted(edges.values(), key=lambda edge: (edge.line, edge.source_symbol_id, edge.target_symbol_id)))
    return ordered, unresolved


def _resolve_call_site(
    *,
    site: PythonCallSite,
    by_name: Mapping[str, list[str]],
    by_qualified: Mapping[str, list[str]],
    local_names: Mapping[str, list[str]],
    local_classes: Mapping[str, tuple[str, str]],
) -> PythonCallEdge | None:
    """Bounded, deterministic name-resolution rules (heuristic by design)."""
    if site.name is not None:
        local_hit = _unique(local_names.get(site.name))
        if local_hit is not None:
            return PythonCallEdge(site.source_symbol_id, local_hit, "local", site.line)
        global_hit = _unique(by_name.get(site.name))
        if global_hit is not None:
            return PythonCallEdge(site.source_symbol_id, global_hit, "global_unique", site.line)
    if site.base is not None and site.attr is not None:
        class_binding = local_classes.get(site.base)
        if class_binding is None:
            global_class = _unique(by_name.get(site.base))
            if global_class is not None:
                class_binding = _class_binding_for_symbol(global_class)
        if class_binding is not None:
            file, class_qualified = class_binding
            method_qualified = f"{class_qualified}.{site.attr}"
            target = _unique(
                [
                    symbol_id
                    for symbol_id in by_qualified.get(method_qualified, [])
                    if symbol_id.startswith(f"py:{file}::")
                ]
            )
            if target is not None:
                return PythonCallEdge(site.source_symbol_id, target, "class_attribute", site.line)
        global_hit = _unique(by_name.get(site.attr))
        if global_hit is not None:
            return PythonCallEdge(site.source_symbol_id, global_hit, "global_unique", site.line)
    return None


def _class_binding_for_symbol(symbol_id: str) -> tuple[str, str] | None:
    """Split ``py:<file>::<Class>`` into its (file, class-qualified) binding."""
    prefix, separator, qualified = symbol_id.partition("::")
    if separator != "::" or not prefix.startswith("py:"):
        return None
    return prefix[len("py:") :], qualified


def _unique(values: list[str] | None) -> str | None:
    if not values:
        return None
    ordered = sorted(set(values))
    if len(ordered) != 1:
        return None
    return ordered[0]
