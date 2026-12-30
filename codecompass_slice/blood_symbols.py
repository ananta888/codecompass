"""Blood syntax facts. Tree-sitter is optional and never loads repository code."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterator, Mapping
from typing import TYPE_CHECKING, TypedDict

from .records import _graph_edge_record, file_node_id

if TYPE_CHECKING:
    from tree_sitter import Node

REVISION = "53868306130cb4039580b2d12bf9d57684f93ab8"
CLAUSES = {"needs_clause", "fails_clause", "requires_clause", "ensures_clause"}


class BloodError(ValueError):
    """The input could not be checked against the supported Blood syntax."""


class Span(TypedDict):
    line_start: int
    line_end: int
    byte_start: int
    byte_end: int


class Fact(TypedDict):
    kind: str
    text: str
    span: Span


class Symbol(Fact):
    qualified_name: str
    namespace: str
    private: bool
    clauses: list[Fact]
    declared_needs: list[str]
    declared_fails: list[str]
    calls: list[Fact]


class Module(TypedDict):
    symbols: list[Symbol]
    errors: list[str]


def span(node: Node) -> Span:
    return Span(
        line_start=node.start_point.row + 1,
        line_end=node.end_point.row + 1,
        byte_start=node.start_byte,
        byte_end=node.end_byte,
    )


def text(node: Node) -> str:
    return node.text.decode("utf-8")


def walk(node: Node) -> Iterator[Node]:
    pending = [node]
    while pending:
        current = pending.pop()
        yield current
        pending.extend(reversed(current.named_children))


def grammar_revision() -> str:
    try:
        import codecompass_blood_grammar as grammar
    except (ImportError, OSError):
        return "absent"
    return getattr(grammar, "revision", "unknown")


def parse_tree(source: str) -> Node:
    try:
        import codecompass_blood_grammar as grammar
        from tree_sitter import Language, Parser

        if grammar.revision != REVISION:
            raise BloodError("parser_revision_mismatch:blood")
        parser = Parser(Language(grammar.language()))
    except (ImportError, AttributeError, TypeError, OSError) as exc:
        raise BloodError("parser_unavailable:blood") from exc
    root = parser.parse(source.encode()).root_node
    if root.has_error:
        bad = next((n for n in walk(root) if n.is_error or n.is_missing or any(c.is_missing for c in n.children)), root)
        raise BloodError(f"blood_syntax:{bad.start_point.row + 1}:{bad.start_point.column + 1}")
    return root


def _declared(item: Node, kind: str) -> list[str]:
    names: list[str] = []
    for clause in item.named_children:
        if clause.type != kind:
            continue
        for group in clause.named_children:
            if group.type == "path":
                names.append(text(group))
            if group.type != "brace_list":
                continue
            dotted = False
            for child in group.children:
                if child.type == ".":
                    dotted = True
                elif child.is_named and not child.is_extra:
                    if dotted and names:
                        names[-1] += "." + text(child)
                    else:
                        names.append(text(child))
                    dotted = False
    return names


def _definitions(item: Node, owner: str = "") -> Iterator[Symbol]:
    name = "".join(text(n) for n in item.children_by_field_name("name") if not n.is_extra)
    if item.type == "impl_item":
        name = f"impl {text(item.child_by_field_name('trait'))} for {text(item.child_by_field_name('type'))}"
    if not name:
        return
    qualified = f"{owner}.{name}" if owner else name
    clauses = [
        Fact(kind=c.type.removesuffix("_clause"), text=text(c), span=span(c))
        for c in item.named_children
        if c.type in CLAUSES
    ]
    calls = []
    for child in item.named_children:
        if child.type.endswith("_item"):
            continue
        for node in walk(child):
            if node.type in {"call_expr", "generic_call_expr"}:
                calls.append(Fact(kind="call", text=text(node.child_by_field_name("function")), span=span(node)))
    yield Symbol(
        kind=item.type.removesuffix("_item"),
        text=name,
        span=span(item),
        qualified_name=qualified,
        namespace=owner,
        clauses=clauses,
        calls=calls,
        declared_needs=_declared(item, "needs_clause"),
        declared_fails=_declared(item, "fails_clause"),
        private=any(c.type == "visibility" and text(c) == "priv" for c in item.named_children),
    )
    for child in item.named_children:
        if child.type.endswith("_item"):
            yield from _definitions(child, qualified)


def parse_blood_module(path: str, source: str) -> Module:
    try:
        root = parse_tree(source)
    except BloodError as exc:
        return Module(symbols=[], errors=[f"{path}:{exc}"])
    symbols: list[Symbol] = []
    namespace = ""
    for item in root.named_children:
        if item.type == "namespace_item":
            namespace = ".".join(text(n) for n in item.named_children if not n.is_extra)
        elif item.type.endswith("_item"):
            symbols.extend(_definitions(item, namespace))
    return Module(symbols=symbols, errors=[])


def symbol_id(path: str, symbol: Symbol) -> str:
    return f"blood:{path}:{symbol['span']['byte_start']}::{symbol['qualified_name']}"


def link_blood_modules(modules: Mapping[str, Module]) -> tuple[list[dict], int]:
    """Resolve only unique visible names. Calls remain heuristic, including qualified calls."""
    names: dict[str, list[tuple[str, Symbol]]] = defaultdict(list)
    for path, module in modules.items():
        for symbol in module["symbols"]:
            if symbol["kind"] == "fn":
                names[symbol["qualified_name"]].append((path, symbol))

    records = []
    unresolved = 0
    for path, module in sorted(modules.items()):
        for symbol in module["symbols"]:
            key = symbol_id(path, symbol)
            records.extend(
                [
                    {
                        "_provenance": {"output_kind": "graph_nodes"},
                        "id": key,
                        "kind": symbol["kind"],
                        "name": symbol["qualified_name"],
                        "file": path,
                        "content": symbol["qualified_name"],
                        "attributes": symbol,
                    },
                    {
                        "_provenance": {"output_kind": "semantic_nodes"},
                        "id": key,
                        "kind": "code_symbol",
                        "semantic_kind": symbol["kind"],
                        "symbol": symbol["text"],
                        "language": "blood",
                        "file": path,
                        "attributes": symbol,
                        "provenance": {"file": path, **symbol["span"]},
                    },
                    _graph_edge_record(file_node_id(path), key, "contains", 1.0),
                ]
            )
            for fact in symbol["clauses"]:
                clause = f"{key}#{fact['kind']}:{fact['span']['byte_start']}"
                records.extend(
                    [
                        {
                            "_provenance": {"output_kind": "graph_nodes"},
                            "id": clause,
                            "kind": "blood_clause",
                            "name": fact["kind"],
                            "file": path,
                            "content": fact["text"],
                            "attributes": fact,
                        },
                        _graph_edge_record(key, clause, "declares_" + fact["kind"], 1.0),
                    ]
                )
            for call in symbol["calls"]:
                name = call["text"]
                local = ".".join(filter(None, (symbol["namespace"], name)))
                choices = {local, name} if "." in name else {local}
                targets = [
                    symbol_id(p, s) for q in choices for p, s in names.get(q, ()) if p == path or not s["private"]
                ]
                if len(targets) != 1:
                    unresolved += 1
                    continue
                records.append(_graph_edge_record(key, targets[0], "calls_probable_target", 0.7, heuristic=True))
                records.append(
                    {
                        "_provenance": {"output_kind": "semantic_edges"},
                        "source": key,
                        "target": targets[0],
                        "edge_type": "calls_probable_target",
                        "confidence": 0.7,
                        "attributes": {"heuristic": True, **call},
                        "provenance": {"file": path, **call["span"]},
                    }
                )
    return records, unresolved
