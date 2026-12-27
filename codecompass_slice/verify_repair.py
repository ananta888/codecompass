"""One-edit repair proposals for the normalized model. Never edit a user's source."""

from dataclasses import replace

from .verify_model import OPS, contract, evaluate, parse


def render(parts, language):
    lines = []
    for rule in parts:
        expr = rule.value.render().replace("(", "").replace(")", "").replace("+ -", "- ")
        condition = rule.condition().replace("(", "").replace(")", "")
        if language == "py":
            lines.append((f"    if {condition}:\n        " if rule.op else "    ") + "return " + expr + "\n")
        else:
            lines.append((f"if ({condition}) " if rule.op else "") + "return " + expr + ";\n")
    return "".join(lines)


def suggest(report, source, suffix, tools, timeout):
    from .verify import verify

    if report["status"] not in {"counterexample", "undefined_c_overflow"}:
        return {"status": "not_applicable"}
    _, spec = contract(report["contract"])
    _, parts = parse(source, suffix)
    values = list(dict.fromkeys(r.value for r in spec))
    limits = sorted({r.limit for r in spec if r.op})
    for i, original in enumerate(parts):
        alternatives = [replace(original, value=v) for v in values]
        if original.op:
            alternatives.extend(replace(original, op=op) for op in OPS)
            alternatives.extend(replace(original, limit=n) for n in limits)
        for row in alternatives:
            if row == original:
                continue
            revised = parts.copy()
            revised[i] = row
            if any(evaluate(revised, t["x"]) != t["expected"] for t in report["tests"]):
                continue
            if suffix == ".py":
                code = "def candidate(x: int) -> int:\n" + render(revised, "py")
            else:
                head = "int candidate(int x)" if suffix == ".c" else "function candidate(x)"
                code = head + "{\n" + render(revised, "c") + "}\n"
            outcome = verify(code, suffix, report["contract"], tools, timeout)
            if not outcome["accepted"]:
                return {"status": "rejected", "reason": outcome["status"], "attempted_path": i}
            return {
                "status": "proposal",
                "source": code,
                "changed_path": i,
                "replayed_vectors": len(report["tests"]),
                "verification": outcome,
            }
    return {"status": "no_single_edit_found"}
