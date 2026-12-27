"""Conservative source-level Lean step extraction, without executing the repository.

Line numbers are one-based, dependencies are zero-based earlier local binders.
These are lexical uses. Implicit arguments, tactic state and elaborator choices
are deliberately outside this representation.
"""

from __future__ import annotations

import re

from .lean_symbols import _BOUNDARY, _DECL, _lines

_NAME = re.compile(r"[^\W\d][\w']*")
_WORD = re.compile(r"(?<![.\w'])([^\W\d][\w']*)")
_REWRITE = {"rw", "rwa", "erw", "grw", "rewrite", "simp", "simpa", "simp_all", "dsimp", "simp_rw"}
_CASES = {"cases", "rcases", "by_cases", "induction", "case", "next", "match"}
_INTRO = {"intro", "intros", "rintro", "rename_i", "by_contra", "filter_upwards"}
_BASIC = {"have", "let", "set", "obtain", "apply", "refine", "exact", "calc"}
_BLOCK = re.compile(r"(?:\bby|\bwhere|\bwith|=>|↦|\bcalc|\bdo)\s*$")


def _scan(text, depth=0):
    """Yield offsets and nesting depth just before each source character."""
    for i, char in enumerate(text):
        yield i, depth
        if char in "([{⟨⟪":
            depth += 1
        elif char in ")]}⟩⟫":
            depth = max(0, depth - 1)
    yield len(text), depth


def _body(lines, start, end):
    depth = 0
    begun = False
    for offset, text in _lines("\n".join(lines[start - 1 : end])):
        line = start + offset - 1
        if offset == 1:
            decl = _DECL.match(text)
            if not decl or decl[1] not in {"lemma", "theorem", "def", "abbrev"}:
                return
        elif _DECL.match(text) or _BOUNDARY.match(text):
            return
        raw = lines[line - 1]
        indent = len(raw) - len(raw.lstrip())
        if not begun:
            for i, depth in _scan(text, depth):
                if not depth and text.startswith(":=", i):
                    text = text[i + 2 :].strip()
                    begun = True
                    break
            if not begun:
                continue
        if text:
            yield line, indent, text


def _groups(rows):
    # Keep continuations and tactic arguments on their owning step.
    first = last = base = 0
    pending = ""
    depth = 0
    for line, indent, text in rows:
        if pending and not depth and (indent <= base or _BLOCK.search(pending) or text.startswith(("·", "| ", "_ "))):
            yield first, last, base, pending
            pending = ""
        if not pending:
            first, base = line, indent + (2 if text.startswith("· ") else 0)
        last = line
        pending = (pending + " " + text).strip()
        for _, depth in _scan(text, depth):
            pass
    if pending:
        yield first, last, base, pending


def _pattern(text):
    if not re.fullmatch(r"[\w' ,⟨⟩()]+", text):
        return []
    return [word for word in _NAME.findall(text) if word not in {"_", "rfl"}]


def _analyse(text, term):
    """Return kind, newly introduced identifiers and their source of dependencies."""
    match = _NAME.match(text)
    cmd = match[0] if match else ""
    rest = text[len(cmd) :].strip()
    if re.search(r"(?<![\w'.])(?:sorry|admit)\b", text):
        return "hole", [], text
    if term:
        lam = re.search(r"\bfun\s+([\w' ⟨⟩,]+?)\s*(?:↦|=>)", text)
        return "term", _pattern(lam[1]) if lam else [], text
    if cmd in {"have", "let", "set", "obtain"}:
        pat, _, used = rest.partition(":")
        names = _pattern(pat)
        if not pat and cmd in {"have", "obtain"}:
            names = ["this"]
        if cmd == "set" and " with " in used:
            used, _, extra = used.rpartition(" with ")
            names += _pattern(extra)
        return cmd, names, used
    if cmd in _INTRO:
        if cmd == "filter_upwards":
            used, _, pat = rest.rpartition(" with ")
            return "intro", _pattern(pat) if used else [], used or rest
        return "intro", _pattern(rest), ""
    if cmd in _CASES or text.startswith("| "):
        if cmd == "by_cases":
            name, _, used = rest.partition(":")
            return "cases", _pattern(name) if used else [], used or rest
        if cmd == "rcases":
            used, _, pat = rest.partition(" with ")
            return "cases", _pattern(pat), used
        if cmd in {"case", "next"} or text.startswith("| "):
            branch, _, used = rest.partition("=>")
            pat = branch if cmd == "next" else branch.lstrip("| ").partition(" ")[2]
            return "cases", _pattern(pat), used
        return "cases", [], rest
    if cmd in _REWRITE:
        return "rewrite", [], rest
    if text.startswith("_ "):
        return "calc", [], text
    return cmd if cmd in _BASIC else "tactic", [], rest if cmd else text


def _parts(text):
    start = 0
    for i, depth in _scan(text):
        if not depth and text.startswith(";", i) and not text.startswith("<;>", max(0, i - 1)):
            yield text[start:i].strip()
            start = i + 1
    yield text[start:].strip()


def extract_steps(lines: list[str], start: int, end: int) -> list[dict]:
    """Extract the body of one declaration from an inclusive line range."""
    if not 1 <= start <= end <= len(lines):
        return []
    steps = []
    # Each entry records the base column, binder index and whether the
    # introduction is deferred until the end of its nested proof.
    scopes = []
    term = True
    for first, last, indent, raw in _groups(_body(lines, start, end)):
        if term and re.match(r"by\b", raw):
            raw = raw[2:].strip()
            term = False
        branch = raw.startswith(("·", "| ", "case ", "next "))
        while scopes and (scopes[-1][0] > indent or (branch and scopes[-1][0] == indent and scopes[-1][3])):
            scopes.pop()
        if scopes and scopes[-1][0] == indent and scopes[-1][2]:
            col, idx, _, sibling = scopes[-1]
            scopes[-1] = (col, idx, False, sibling)
        if raw.startswith("·"):
            raw = raw[1:].strip()
        for text in _parts(raw):
            if not text:
                continue
            kind, names, used = _analyse(text, term)
            active = {}
            for column, idx, delayed, _ in scopes:
                if delayed and indent > column:
                    continue
                for name in steps[idx]["binds"]:
                    active[name] = idx
            deps = {
                active[m[1]] for m in _WORD.finditer(used) if m[1] in active and not re.match(r"\s*:=", used[m.end() :])
            }
            if names:
                delayed = kind in {"let", "have", "obtain", "set"} and bool(_BLOCK.search(text))
                scopes.append((indent, len(steps), delayed, branch))
            steps.append(dict(line=first, end=last, kind=kind, text=text, binds=names, depends=sorted(deps)))
            term = False
    return steps
