"""Small-model Lean context. Preserve source numbering and distinguish syntax from proof."""

from __future__ import annotations

import re
from collections import defaultdict

from .lean_symbols import _BOUNDARY, _DECL, _lines

NAME = r"[\w'.]+"
# Explain common Lean forms rather than guessing mathematical content.
RULES = (
    ("abs_sum_le_sum_abs", "Dreiecksungleichung: Betrag der Summe ≤ Summe der Beträge."),
    ("sum_le_card_nsmul", "Summe durch Anzahl mal Einzelschranke abschätzen."),
    ("pow_le_pow_left₀", "Potenzen über die Ordnung ihrer Basen vergleichen."),
    ("sum_congr_of_eq_on_inter", "Summanden auf dem Schnitt der Indexbereiche vergleichen."),
    ("filter_upwards", "Schließlich geltende Bedingungen gemeinsam verwenden."),
    ("linarith", "Lineare Beziehungen kombinieren."),
    ("by_contra", "Beweis durch Widerspruch."),
    ("funext", "Funktionsgleichheit punktweise beweisen."),
    ("induction", "Induktionsschritt beachten."),
    ("le_of_mul_le_mul_left", "Gemeinsamen positiven Faktor einer Ungleichung kürzen."),
)


def _short(text, limit):
    if len(text) <= limit:
        return text
    if limit < 2:
        return ""
    return text[: limit - 1].rsplit(" ", 1)[0] + "…"


def _doc(lines, start):
    end = start - 2
    while end >= 0 and not lines[end].strip():
        end -= 1
    if end < 0 or not lines[end].rstrip().endswith("-/"):
        return None
    depth = 0
    for i in range(end, max(-1, end - 64), -1):
        for m in reversed(list(re.finditer(r"/-|-/", lines[i]))):
            depth += 1 if m[0] == "-/" else -1
            if depth == 0:
                if not lines[i].lstrip().startswith("/--") or m.start() != len(lines[i]) - len(lines[i].lstrip()):
                    return None
                text = " ".join(" ".join(lines[i : end + 1]).strip()[3:-2].split())
                return (i + 1, end + 1, text)
    return None


def _parts(code):
    depth = 0
    for i, c in enumerate(code):
        if c in "([{⟨":
            depth += 1
        if c in ")]}⟩":
            depth = max(0, depth - 1)
        if not depth and code.startswith(":=", i):
            return code[:i].strip(), code[i + 2 :].strip()
    return code, ""


def _hint(kind, body):
    if kind in {"def", "abbrev"}:
        return "Definition, keine zusätzliche Beweisannahme."
    if kind not in {"theorem", "lemma"}:
        return ""
    if re.fullmatch(NAME, body) and body not in {"sorry", "admit", "by", "rfl", "trivial"}:
        return f"Direkte Wiederverwendung: {body} ist selbst der Beweisterm. Kein zweiter Beweis."
    lam = re.fullmatch(r"fun ([\w' ]+) (?:↦|=>) (" + NAME + r")( [\w' ]+)?", body)
    if lam:
        extra = " Anonyme Argumente werden nicht explizit weitergereicht." if "_" in lam[1].split() else ""
        return f"Spezialisierung durch Anwendung von {lam[2]} auf die angegebenen Argumente." + extra
    app = re.fullmatch(r"(" + NAME + r") ([\w'.]+(?: [\w'.]+)*)", body)
    if app and app[1] not in {"by", "fun", "show", "let", "have", "exact"}:
        return f"Direkte Anwendung von {app[1]} mit {app[2]} als Argument."
    tokens = set(re.findall(r"[\w']+", body))
    return " ".join(msg for token, msg in RULES if token in tokens)[:245]


def build_context(evidence, sources, *, per_source=620):
    """Compile retrieved declarations into an ordered, bounded German reading aid."""
    limit = max(160, min(1600, per_source))
    selected = []
    for row in evidence[:10]:
        key = row["id"]
        path, sep, name = key[5:].rpartition("::")
        if not sep or not key.startswith("lean:"):
            continue
        path, _, line = path.rpartition(":")
        if not line.isdecimal() or not sources.digests.get(path):
            continue
        lines = sources.lines(path)
        start = int(line)
        if not lines or not 1 <= start <= len(lines):
            continue
        piece = []
        for offset, text in _lines("\n".join(lines[start - 1 : start + 159])):
            if offset > 1 and (_DECL.match(text) or _BOUNDARY.match(text)):
                break
            piece.append((start - 1 + offset, text))
        if not piece or piece[0][0] != start:
            continue
        decl = _DECL.match(piece[0][1])
        if not decl or decl[2] != name:
            continue
        selected.append((key, path, start, decl[1], name, piece, _doc(lines, start)))
    if len(selected) != len(evidence[:10]):
        return None
    cards = []
    lookup = defaultdict(list)
    for num, (_, _, _, _, name, _, _) in enumerate(selected, 1):
        lookup[name.split(".")[-1]].append(num)
    for num, (key, path, start, kind, name, piece, doc) in enumerate(selected, 1):
        code = " ".join(text for _, text in piece)
        head, body = _parts(code)
        refs = {}
        for line, text in piece:
            for tok in re.findall(r"[\w']+", text):
                ids = lookup.get(tok, [])
                if len(ids) == 1 and ids[0] != num:
                    refs.setdefault(ids[0], line)
        role = "Ziel" if num == 1 else ("Definition" if kind in {"def", "abbrev"} else "Hilfssatz")
        fields = [f"{role} {name}"]
        hint = _hint(kind, body)
        if hint and (num == 1 or not doc):
            fields.append(hint)
        if refs:
            fields.append("Verweise: " + " ".join(f"[{i}]" for i in refs))
        if doc:
            fields.append("Kommentar: " + _short(doc[2], 300))
        statement = head[_DECL.match(code).end() :].strip().removeprefix(":").strip()
        if statement and (not doc or num == 1):
            fields.append("Aussage: " + statement)
        if num == 1 and len(body) > 260:
            body = body[:128].rsplit(" ", 1)[0] + " … " + body[-125:].split(" ", 1)[-1]
        if body and (not doc or num == 1) and not body.startswith("by "):
            fields.append(("Wert: " if kind in {"def", "abbrev"} else "Term: ") + body)
        if body.startswith("by ") and num == 1:
            fields.append("Schritte: " + body[3:])
        if not doc and not statement and not body:
            fields.append("Ausschnitt unvollständig.")
        text = "\n".join(fields)
        cards.append(
            dict(
                number=num,
                id=key,
                file=path,
                line_start=start,
                line_end=piece[-1][0],
                sha256=sources.digests[path],
                doc_lines=list(doc[:2]) if doc else None,
                references=[dict(number=i, line=line) for i, line in refs.items()],
                text=_short(text, limit),
                truncated=" … " in body
                or len(text) > limit
                or bool(doc and len(doc[2]) > 300)
                or piece[-1][0] == start + 159,
            )
        )
    return dict(
        schema="codecompass.lean_context.v1",
        heuristic=True,
        cards=cards,
        text="\n\n".join(f"[{c['number']}] {c['text']}" for c in cards),
    )


def prompt_bundle(reply, *, chain=False):
    """Build a compact chat request with a separate citation map. No inference."""
    context = reply.get("lean_context")
    warnings = list(reply["warnings"])
    messages, citations = [], []
    if chain:
        warnings.extend((reply.get("lean_chain") or {}).get("warnings", []))
    if (
        context
        and context["cards"]
        and (not chain or reply.get("lean_chain"))
        and not {"source_changed_reindex", "legacy_index_reindex", "ambiguous_symbol"}.intersection(warnings)
    ):
        messages = [
            {"role": "system", "content": SYSTEM},
            {
                "role": "user",
                "content": "Quellen:\n"
                + (reply["lean_chain"] if chain else context)["text"]
                + "\n\nFrage: "
                + reply["question"],
            },
        ]
        citations = [{k: v for k, v in card.items() if k != "text"} for card in context["cards"]]
    else:
        warnings.append("lean_prompt_unavailable")
    return dict(
        schema="codecompass.lean_prompt.v1",
        manifest_hash=reply["manifest_hash"],
        heuristic=True,
        mode="chain" if chain else "cards",
        messages=messages,
        citations=citations,
        warnings=warnings,
    )


SYSTEM = (
    "Du erklärst einen Lean-Beweis. Antworte auf Deutsch in höchstens 65 Wörtern. Erkläre den "
    "mathematischen Schritt, die nötigen Voraussetzungen und die Rolle der genannten Lemmata. "
    "Belege Aussagen mit [1], [2] usw., sofern passende Quellen vorliegen. Nenne fehlende Belege "
    "oder Unsicherheit ausdrücklich. Keine erfundenen Quellen. Keine Einleitung."
)
