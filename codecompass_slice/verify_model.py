"""Small, closed integer fragment shared by Python, C, JS and verification tools."""

from __future__ import annotations

import ast
import operator
import re
from dataclasses import dataclass

LOW, HIGH = -(2**31), 2**31 - 1
OPS = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge, "==": operator.eq, "!=": operator.ne}
NUM = r"-?(?:0|[1-9][0-9]{0,9})"
EXPR = rf"(?:-?x|x\s*[+-]\s*(?:0|[1-9][0-9]{{0,9}})|{NUM})"
COND = rf"x\s*(?:==|!=|<=|>=|<|>)\s*{NUM}"


def integer(n):
    if type(n) is not int or not LOW <= n <= HIGH:
        raise ValueError("expected an int32")
    return n


@dataclass(frozen=True)
class Expr:
    sign: int
    offset: int

    def apply(self, x):
        return self.sign * x + self.offset

    def render(self):
        if not self.sign:
            return f"({self.offset})"
        if self.sign == -1:
            return "(-x)"
        return f"(x + ({self.offset}))" if self.offset else "x"


def expression(text):
    if not isinstance(text, str) or not re.fullmatch(EXPR, text, re.ASCII):
        raise ValueError("expected x, -x, x +/- constant or integer")
    value = "".join(text.split())
    if value == "-x":
        return Expr(-1, 0)
    if value.startswith("x"):
        offset = integer(int(value[1:] or 0))
        if abs(offset) > HIGH:
            raise ValueError("offset out of range")
        return Expr(1, offset)
    return Expr(0, integer(int(value)))


@dataclass(frozen=True)
class Rule:
    op: str
    limit: int
    value: Expr

    def test(self, x):
        return OPS[self.op](x, self.limit) if self.op else True

    def condition(self, lean=False):
        if not self.op:
            return "True"
        op = {"==": "=", "!=": "≠"}.get(self.op, self.op) if lean else self.op
        return f"x {op} ({self.limit})"


def rule(test, value):
    if test is None:
        return Rule("", 0, expression(value))
    match = re.fullmatch(rf"x\s*(==|!=|<=|>=|<|>)\s*({NUM})", test, re.ASCII) if isinstance(test, str) else None
    if not match:
        raise ValueError("expected x compared with an integer")
    return Rule(match[1], integer(int(match[2])), expression(value))


def contract(data):
    if (
        not isinstance(data, dict)
        or set(data) != {"version", "requires", "ensures"}
        or type(data["version"]) is not int
        or data["version"] != 1
    ):
        raise ValueError("expected contract v1 with requires and ensures")
    bounds, rows = data["requires"], data["ensures"]
    if not isinstance(bounds, list) or len(bounds) != 2 or integer(bounds[0]) > integer(bounds[1]):
        raise ValueError("invalid inclusive domain")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 16:
        raise ValueError("expected one to sixteen ordered postconditions")
    result = []
    for i, item in enumerate(rows):
        if (
            not isinstance(item, dict)
            or set(item) != {"when", "result"}
            or (item["when"] is None) != (i == len(rows) - 1)
        ):
            raise ValueError("only the final clause must have a null guard")
        result.append(rule(item["when"], item["result"]))
    return tuple(bounds), result


def _python(source):
    try:
        tree = ast.parse(source)
    except (SyntaxError, RecursionError, ValueError) as exc:
        raise ValueError("invalid Python source") from exc
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
        raise ValueError("expected a single function")
    fn = tree.body[0]
    if (
        fn.decorator_list
        or getattr(fn, "type_params", [])
        or ast.unparse(fn.args) not in ("x", "x: int")
        or (fn.returns and ast.unparse(fn.returns) != "int")
    ):
        raise ValueError("expected one input x and optional int annotations")
    body = list(fn.body)
    parts = []
    while body and isinstance(body[0], ast.If):
        branch = body.pop(0)
        if len(branch.body) != 1 or not isinstance(branch.body[0], ast.Return) or (branch.orelse and body):
            raise ValueError("expected a guarded return")
        if not branch.body[0].value:
            raise ValueError("empty return")
        parts.append(rule(ast.unparse(branch.test), ast.unparse(branch.body[0].value)))
        if branch.orelse:
            body = branch.orelse
    if len(body) != 1 or not isinstance(body[0], ast.Return) or not body[0].value:
        raise ValueError("expected final return")
    return fn.name, parts + [rule(None, ast.unparse(body[0].value))]


def parse(source, suffix):
    if len(source) > 16384 or not source.isascii() or "\x00" in source:
        raise ValueError("expected at most 16 KiB of ASCII source")
    if suffix == ".py":
        name, parts = _python(source)
    elif suffix in {".js", ".c"}:
        head = (
            r"int\s+([A-Za-z_]\w*)\s*\(\s*int\s+x\s*\)"
            if suffix == ".c"
            else r"function\s+([A-Za-z_]\w*)\s*\(\s*x\s*\)"
        )
        m = re.fullmatch(r"\s*" + head + r"\s*\{(.*)\}\s*", source, re.S)
        if not m:
            raise ValueError("expected int f(int x) or function f(x)")
        name, body = m[1], m[2].strip()
        parts = []
        while body.startswith("if"):
            m = re.match(rf"if\s*\(\s*({COND})\s*\)\s*(\{{)?\s*return[ \t]+({EXPR})\s*;\s*(?(2)\}})", body)
            if not m:
                raise ValueError("expected if (x op n) return expr;")
            parts.append(rule(m[1], m[3]))
            body = body[m.end() :].strip()
        m = re.fullmatch(rf"return[ \t]+({EXPR})\s*;", body)
        if not m:
            raise ValueError("expected final return")
        parts.append(rule(None, m[1]))
    else:
        raise ValueError("expected .py, .c or .js")
    if len(parts) > 16:
        raise ValueError("at most 16 paths")
    return name, parts


def evaluate(parts, x):
    return next(row.value.apply(x) for row in parts if row.test(x))


def paths(parts):
    prior = []
    for row in parts:
        yield prior.copy(), row
        if row.op:
            prior.append(row)


def solve(bounds, parts, spec, suffix, timeout=2000):
    """Check all exits separately. Preserve unknown and unreachable results."""
    import z3

    x = z3.Int("x")
    solver = z3.Solver()
    solver.set(timeout=timeout)
    solver.add(bounds[0] <= x, x <= bounds[1])
    expected = spec[-1].value.apply(x)
    for row in reversed(spec[:-1]):
        expected = z3.If(row.test(x), row.value.apply(x), expected)
    results = []
    inputs = set(bounds)
    for row in parts + spec:
        if row.op:
            inputs.update(i for i in range(row.limit - 1, row.limit + 2) if bounds[0] <= i <= bounds[1])

    def check(condition):
        solver.push()
        solver.add(condition)
        answer = solver.check()
        data = {"status": str(answer)}
        if answer == z3.sat:
            value = solver.model().eval(x, model_completion=True).as_long()
            inputs.add(value)
            data["x"] = value
        if answer == z3.unknown:
            data["reason"] = solver.reason_unknown()
        solver.pop()
        return data

    for i, (prior, row) in enumerate(paths(parts)):
        solver.push()
        solver.add(*[z3.Not(r.test(x)) for r in prior], row.test(x))
        actual = row.value.apply(x)
        item = {"path": i, "reach": check(True), "violation": check(actual != expected)}
        if suffix == ".c":
            item["overflow"] = check(z3.Or(actual < LOW, actual > HIGH))
        results.append(item)
        solver.pop()
    checks = [c["status"] for p in results for k, c in p.items() if k != "path"]
    if any(p.get("overflow", {}).get("status") == "sat" for p in results):
        status = "undefined_c_overflow"
    elif any(p["violation"]["status"] == "sat" for p in results):
        status = "counterexample"
    elif "unknown" in checks:
        status = "unknown"
    else:
        status = "unsat_model"
    return status, results, sorted(inputs)
