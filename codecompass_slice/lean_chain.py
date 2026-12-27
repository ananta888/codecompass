"""Static Lean dependency slices. No elaboration, execution or inference."""

import re

from .lean_context import _hint, _parts, _short
from .lean_steps import extract_steps
from .lean_symbols import _DECL, _TOKEN, _lines


def _links(text, names, shadow):
    for match in _TOKEN.finditer(text):
        tok = match.group()
        parts = tok.split(".")
        if parts[0] in shadow:
            continue
        direct = [i for i, n in names.items() if tok == n or tok.startswith(n + ".")]
        if direct:
            yield max(direct, key=lambda i: len(names[i])), "name"
            continue
        for part in parts:
            candidates = [i for i, n in names.items() if n.split(".")[-1] == part]
            if len(candidates) == 1:
                yield candidates[0], "suffix"
            elif candidates:
                yield None, "ambiguous"


def _order(nodes, issues):
    done, active, order = set(), set(), []

    def visit(i):
        if i in active:
            issues.append(f"cycle:{i}")
            return
        if i in done:
            return
        active.add(i)
        for j in nodes[i]["uses"]:
            visit(j)
        active.remove(i)
        done.add(i)
        order.append(i)

    visit(1)
    return order


def _guide(body, kind):
    hint = _hint(kind, body)
    bound = re.search(r"sum_le_card_nsmul\s+_\s+_\s+\(([^()]+)\)", body)
    if bound:
        hint += " Angesetzte Einzelschranke: " + bound[1] + "."
    if re.search(r"\b(?:simp|grind|simp_all)\b", body):
        hint += " Die angegebenen Regeln stehen der Automatik zur Verfügung."
    return hint.strip()


def _render(nodes, order, issues):
    root = nodes[1]
    result = ["[1] " + root["name"] + " — " + root["guide"]]
    if root["kind"] in {"def", "abbrev"}:
        result.append("Wert: " + _short(root["body"], 260))
    elif not root["direct"]:
        result.append("Ziel: " + _short(root["statement"], 245))
    if root["doc"] and not root["direct"]:
        result.append("Kommentar [1]: " + _short(root["doc"], 300))
    if issues:
        result.append("Unvollständige oder mehrdeutige Kette. Keine Beweisbestätigung.")
    for i in order:
        node = nodes[i]
        if i != 1:
            role = {"def": "Definition", "abbrev": "Definition", "axiom": "Annahme"}.get(node["kind"], "Hilfssatz")
            detail = node["guide"] if node["direct"] else node["doc"] or node["statement"]
            result.append(f"[{i}] {role} {node['name']}: " + _short(detail, 295))
            if root["direct"] and i in root["uses"] and not node["direct"] and len(node["body"]) < 300 and node["body"]:
                result.append(f"[{i}] " + _short(node["body"], 260))
        if i != 1 and not node["direct"]:
            continue
        if node["direct"]:
            result.append(f"[{i}] Term: " + node["body"])
        elif i == 1:
            for comment in node["comments"][:4]:
                result.append("[1] Kommentar: " + _short(comment["text"], 145))
        shown = set()
        for step in node["steps"]:
            new = [x for x in step["sources"] if x not in shown]
            if step["depends"] and i == 1 and len(node["steps"]) < 16:
                for dep in step["depends"][:2]:
                    previous = node["steps"][dep]
                    result.append("[1] " + _short(previous["text"], 65) + " → " + _short(step["text"], 75))
            if not new:
                continue
            shown.update(new)
            tags = " ".join(f"[{x}]" for x in new)
            action = {
                "rewrite": "Umformung",
                "have": "Zwischenziel",
                "obtain": "Gewinnung",
                "refine": "Anwendung",
                "let": "Wahl",
                "exact": "Einsetzen",
            }.get(step["kind"], "Verweise")
            if node["direct"]:
                result.append(f"{tags} → [{i}]")
            elif node["kind"] not in {"def", "abbrev"}:
                result.append(f"[{i}] {action} mit {tags}: " + _short(step["text"], 135))
        if not node["direct"] and not shown and node["steps"]:
            result.append(f"[{i}] " + _short(node["body"], 160))
    return _short("\n".join(result), 2600)


def build_chain(context, sources):
    if not context or not context["cards"]:
        return None
    names = {c["number"]: c["id"].rsplit("::", 1)[1] for c in context["cards"]}
    nodes = {}
    issues = []
    for card in context["cards"]:
        i = card["number"]
        lines = sources.lines(card["file"])
        start, end = card["line_start"], card["line_end"]
        raw = lines[start - 1 : end]
        code = " ".join(t for _, t in _lines("\n".join(raw)))
        head, body = _parts(code)
        decl = _DECL.match(head)
        kind = decl[1]
        steps = extract_steps(lines, start, end)
        doc = card["doc_lines"]
        comment = " ".join(" ".join(lines[doc[0] - 1 : doc[1]]).strip()[3:-2].split()) if doc else ""
        comments = [
            dict(line=n, text=_short(s.strip()[2:].strip(), 400))
            for n, s in enumerate(raw, start)
            if s.strip().startswith("--")
        ]
        direct = (
            kind in {"lemma", "theorem"}
            and bool(re.fullmatch(r"(?:fun [\w' ]+ (?:↦|=>) )?[\w'.]+(?: [\w'.]+)*", body))
            and not re.search(r"\b(?:by|sorry|admit|let|have|show|exact)\b", body)
        )
        uses = []
        shadow = set(re.findall(r"[({\[]\s*([\w']+)\s*:", head))
        if end - start >= 159 or len(steps) > 96:
            issues.append(f"scan_limit:{i}")
            direct = False
        for k, step in enumerate(steps[:96]):
            links = {}
            # A local declaration is not a use of the same global name.
            hidden = shadow.union(step["binds"])
            for j, how in _links(step["text"], names, hidden):
                if j is None:
                    issues.append(f"ambiguous:{i}:{k}")
                elif j != i:
                    links[j] = how
                    if j not in uses:
                        uses.append(j)
            if re.search(r"\b(?:sorry|admit)\b", step["text"]):
                issues.append(f"hole:{i}:{k}")
            step.update(index=k, sources=list(links), matches=[dict(number=j, match=h) for j, h in links.items()])
            shadow.update(step["binds"])
            step["truncated"] = len(step["text"]) > 600
            step["text"] = _short(step["text"], 600)
            if direct and k == 0:
                expression = re.split("↦|=>", body)[-1].split()
                head_ids = [j for j, _ in _links(expression[0], names, hidden) if j in links]
                if len(head_ids) == 1:
                    step["application"] = dict(
                        function=head_ids[0],
                        arguments=[j for j, _ in _links(" ".join(expression[1:]), names, hidden) if j in links],
                        form="reuse" if len(expression) == 1 else "apply",
                    )
        if direct and not uses and kind in {"theorem", "lemma"}:
            issues.append(f"unresolved_term:{i}")
        if not steps:
            issues.append(f"no_body:{i}")
        nodes[i] = dict(
            number=i,
            id=card["id"],
            name=names[i],
            file=card["file"],
            sha256=card["sha256"],
            line_start=start,
            line_end=end,
            doc_lines=doc,
            kind=kind,
            uses=uses,
            steps=steps[:96],
            direct=direct,
            statement=_short(head[decl.end() :].strip().removeprefix(":").strip(), 480),
            body=_short(body, 500),
            doc=_short(comment, 480),
            comments=comments[:8],
            guide=_guide(body, kind) if end - start < 159 else "",
        )
    order = _order(nodes, issues)
    text = _render(nodes, order, issues)
    return dict(
        schema="codecompass.lean_chain.v1",
        heuristic=True,
        verified=False,
        order=order,
        nodes=list(nodes.values()),
        warnings=sorted(set(issues)),
        text=text,
        shortened="…" in text,
    )
