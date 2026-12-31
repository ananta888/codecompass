"""Closed lowering of one pure, first-order Blood function. No source evaluation."""

from __future__ import annotations

import ast
import keyword
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, TypedDict

from .blood_symbols import BloodError, Span, parse_tree, span, text, walk

if TYPE_CHECKING:
    from tree_sitter import Node

MIN = -(1 << 63)
MAX = (1 << 63) - 1
TYPES = {"i64": "int", "bool": "bool"}
RUNTIME = """def _i64(value: int) -> int:
    if not -9223372036854775808 <= value <= 9223372036854775807:
        raise OverflowError("integer_overflow")
    return value
"""
RESERVED = {"int", "bool", "type", "main", "true", "false", "std", "assert", "fail", "return", "move"}


class MappingEntry(TypedDict):
    role: str
    source: Span
    python_line_start: int
    python_line_end: int


@dataclass(frozen=True, slots=True)
class Translation:
    namespace: str
    name: str
    parameters: tuple[str, ...]
    result_type: str
    python: str
    mapping: tuple[MappingEntry, ...]


@dataclass(frozen=True, slots=True)
class Expr:
    code: str
    kind: str
    literal: bool = False

    def expect(self, kind: str) -> str:
        if self.kind != kind:
            raise BloodError(f"expected {kind}, got {self.kind}")
        return self.code


def _check(node: Node, valid: bool) -> None:
    if not valid:
        raise BloodError(f"unsupported {node.type} at {node.start_point.row + 1}:{node.start_point.column + 1}")


def _identifier(node: Node) -> str:
    name = text(node)
    _check(
        node, bool(re.fullmatch("[a-z][a-z0-9_]{0,62}", name)) and not keyword.iskeyword(name) and name not in RESERVED
    )
    return name


def _shape(node: Node) -> list[str]:
    return [c.type for c in node.children]


def _expr(node: Node, scope: dict[str, Expr], contract: bool = False) -> Expr:
    def emit(child: Node) -> Expr:
        return _expr(child, scope, contract)

    children = node.children
    match node.type:
        case "block":
            _check(node, _shape(node) == ["{", "statement", "}"])
            return emit(children[1])
        case "statement" | "primary":
            _check(node, len(children) == 1)
            return emit(children[0])
        case "tuple_expr":
            _check(node, len(children) == 3 and node.named_child_count == 1)
            return emit(children[1])
        case "path":
            name = text(node)
            _check(node, name in scope)
            return scope[name]
        case "boolean":
            return Expr({"true": "True", "false": "False"}[text(node)], "bool")
        case "number":
            value = text(node)
            _check(node, bool(re.fullmatch("0|[1-9][0-9]{0,18}", value)) and int(value) <= MAX)
            return Expr(value, "i64", literal=True)
        case "if_expr":
            _check(node, len(children) == 5 and children[3].type == "else")
            condition = emit(children[1]).expect("bool")
            then = emit(children[2])
            other = emit(children[4])
            otherwise = other.expect(then.kind)
            return Expr(f"({then.code} if {condition} else {otherwise})", then.kind, then.literal and other.literal)
        case "unary_expr":
            unary, operand = children
            value = emit(operand)
            if unary.type == "!":
                return Expr(f"(not {value.expect('bool')})", "bool")
            _check(node, unary.type == "-" and not contract and not value.literal)
            return Expr(f"_i64(-{value.expect('i64')})", "i64")
        case "binary_expr":
            lhs, operator, rhs = children
            left, right = emit(lhs), emit(rhs)
            # Do not infer the width or signedness of unconstrained literal operators.
            _check(node, not (left.literal and right.literal))
            a, b = left.code, right.expect(left.kind)
            op = operator.type
            if op in {"==", "!="}:
                return Expr(f"({a} {op} {b})", "bool")
            if op in {"&&", "||"}:
                left.expect("bool")
                return Expr(f"({a} {'and' if op == '&&' else 'or'} {b})", "bool")
            left.expect("i64")
            if op in {"<", "<=", ">", ">="}:
                return Expr(f"({a} {op} {b})", "bool")
            _check(operator, op in {"+", "-", "*"} and not contract)
            return Expr(f"_i64({a} {op} {b})", "i64")
    raise BloodError(f"unsupported expression {node.type} at line {node.start_point.row + 1}")


def translate(source: str) -> Translation:
    if len(source.encode()) > 65536 or "\x00" in source:
        raise BloodError("invalid or oversized Blood input")
    root = parse_tree(source)
    _check(root, sum(1 for _ in walk(root)) <= 400)
    items = [c for c in root.children if c.type != "line_comment"]
    _check(root, [c.type for c in items] == ["namespace_item", "fn_item"])
    ns, fn = items
    _check(ns, _shape(ns) == ["namespace", "identifier"])
    namespace = _identifier(ns.children[1])
    _check(fn, all(not n.is_extra for n in walk(fn)))
    for child in fn.named_children:
        _check(child, child.type not in {"needs_clause", "fails_clause", "tuple_type"})
    kinds = _shape(fn)
    _check(
        fn,
        kinds[:6] == ["visibility", "fn", "identifier", "parameters", "->", "scalar_type"]
        and text(fn.children[0]) == "pub"
        and kinds[-1] == "block"
        and kinds[6:-1] in ([], ["requires_clause"], ["ensures_clause"], ["requires_clause", "ensures_clause"]),
    )
    name = _identifier(fn.children[2])
    params = fn.children[3].named_children
    _check(fn, 1 <= len(params) <= 2)
    result_type = text(fn.children[5])
    _check(fn, result_type in TYPES)
    scope: dict[str, Expr] = {}
    annotations, pre = [], []
    for param in params:
        _check(param, _shape(param) == ["identifier", ":", "scalar_type"])
        arg = _identifier(param.children[0])
        kind = text(param.children[2])
        _check(param, kind in TYPES and arg not in scope and arg != name)
        scope[arg] = Expr(arg, kind)
        annotations.append(f"{arg}: {TYPES[kind]}")
        if kind == "i64":
            pre.append(f"{MIN} <= {arg} <= {MAX}")

    requires = ensures = None
    post = ""
    for clause in fn.children[6:-1]:
        if clause.type == "requires_clause":
            requires = clause
            pre.append(_expr(clause.children[1], scope, True).expect("bool"))
        else:
            ensures = clause
            block = clause.children[1]
            _check(block, _shape(block) == ["{", "block_params", "=>", "statement", "}"])
            binder = _identifier(block.children[1])
            _check(block, binder not in scope)
            bindings = {**scope, binder: Expr("_result", result_type)}
            post = _expr(block.children[3], bindings, True).expect("bool")

    lines = [*RUNTIME.splitlines(), "", ""]
    mapping = []

    def write(node: Node, role: str, *rows: str) -> None:
        start = len(lines) + 1
        lines.extend(rows)
        mapping.append(MappingEntry(role=role, source=span(node), python_line_start=start, python_line_end=len(lines)))

    write(fn, "function", f"def {name}({', '.join(annotations)}) -> {TYPES[result_type]}:")
    lines.append('    """')
    lines.extend(f"    pre: {condition}" for condition in pre)
    if post:
        lines.append("    post: " + re.sub(r"\b_result\b", "__return__", post))
    lines.append('    """')
    for param, (arg, value) in zip(params, scope.items(), strict=True):
        guard = [f"    _i64({arg})"] if value.kind == "i64" else []
        write(
            param,
            "parameter",
            f"    if type({arg}) is not {TYPES[value.kind]}:",
            '        raise TypeError("Blood argument type")',
            *guard,
        )
    if requires:
        write(requires, "requires", f"    if not ({pre[-1]}):", '        raise ValueError("requires_violation")')
    body = fn.children[-1]
    result = _expr(body, scope).expect(result_type)
    write(body, "body", f"    _result = {result}")
    if ensures:
        write(ensures, "ensures", f"    if not ({post}):", '        raise AssertionError("ensures_violation")')
    lines.append("    return _result")
    python = "\n".join(lines) + "\n"
    try:
        ast.parse(python)
    except (SyntaxError, RecursionError) as exc:
        raise BloodError("unsupported Python expression depth") from exc
    return Translation(namespace, name, tuple(v.kind for v in scope.values()), result_type, python, tuple(mapping))
