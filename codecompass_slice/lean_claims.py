"""Revision-bound lexical Lean facts, never a proof checker or a code runner.

Host inputs are the authorized snapshot, revision and complete declaration inventory.
Lean snippets remain untrusted. Only the small rule set below can read their text.
Offsets are half-open UTF-8 byte ranges and line numbers are one-based inclusive.
"""

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from .lean_symbols import _BOUNDARY, _DECL, _lines

_FILE = 2_000_000
_SPAN = 64_000
_MAX_STEPS = 64
_MAX_DEPTH = 10
_KEY = re.compile(r"lean:([^:\\]+\.lean):([1-9][0-9]{0,7})::([\w'.]+)")
_NAME = re.compile(r"[\w']+(?:\.[\w']+)*")
_GROUP = re.compile(r"\[([1-9][0-9]?(?:\s*,\s*[1-9][0-9]?)*)\]")
_RULES = {"identifier", "signature", "proof_term", "direct_alias"}


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _parts(key):
    match = _KEY.fullmatch(key)
    if not match or len(key) > 1024:
        raise ValueError("Invalid Lean declaration ID")
    path, line, name = match.groups()
    if any(p in {"", ".", ".."} for p in path.split("/")) or any(ord(c) < 32 for c in path):
        raise ValueError("Invalid Lean path")
    return path, int(line), name


def resolve(query, inventory):
    """Select a unique explicit name. Short names retain all ambiguous candidates."""
    names = set(_NAME.findall(query[:4096]))
    # Plain words such as "of", "right" or "sum" are also real declarations.
    # In prose only take explicit Lean-looking identifiers or backtick quotes.
    if len(names) > 1:
        quoted = set(re.findall(r"`([\w'.]+)`", query[:4096]))
        names = {name for name in names if name in quoted or re.search(r"[._']|[a-z][A-Z]", name)}
    qualified, short = set(), set()
    for key in inventory:
        _, _, symbol = _parts(key)
        if "." in symbol and symbol in names:
            qualified.add(key)
        if symbol.rsplit(".", 1)[-1] in names:
            short.add(key)
    candidates = sorted(qualified or short)
    if len(candidates) == 1:
        return dict(status="unique", key=candidates[0], candidates=candidates)
    return dict(status="ambiguous" if candidates else "missing", key=None, candidates=candidates)


def citations(text, labels):
    """Parse all citation groups, refusing missing, malformed or unmapped labels."""
    if len(text) > 8192:
        raise ValueError("Citation budget exceeded")
    rest = _GROUP.sub("", text)
    if "[" in rest or "]" in rest:
        raise ValueError("Invalid citation group")
    result = []
    for group in _GROUP.findall(text):
        for number in group.split(","):
            key = labels.get(int(number))
            if not isinstance(key, str) or not key.strip():
                raise ValueError("Missing or ambiguous source ID")
            result.append(key)
    if not result:
        raise ValueError("No citations")
    return tuple(dict.fromkeys(result))


def map_citations(text, sender, recipient):
    """Translate a role's numbers to the recipient's numbers by stable identity."""
    numbers = []
    for key in citations(text, sender):
        matches = [i for i, value in recipient.items() if value == key]
        if len(matches) != 1 or type(matches[0]) is not int or not 1 <= matches[0] <= 99:
            raise ValueError("Ambiguous or invisible recipient evidence")
        numbers.append(matches[0])
    return tuple(numbers)


@dataclass(frozen=True)
class Span:
    repository: str
    revision: str
    key: str
    file_sha256: str
    start: int
    end: int
    line_start: int
    line_end: int
    sha256: str
    truncated: bool

    @property
    def id(self):
        return _digest(json.dumps(asdict(self), sort_keys=True, ensure_ascii=False).encode())


@dataclass(frozen=True)
class Evidence:
    span: Span
    text: str

    def facts(self):
        if self.span.truncated or _digest(self.text.encode()) != self.span.sha256:
            return {}
        # Comments and literals must never supply a proof term. Decline string syntax.
        lines = list(_lines(self.text))
        if not lines or '"' in self.text:
            return {}
        normalized = " ".join(" ".join(line.split()) for _, line in lines)
        header, sep, body = normalized.partition(":=")
        decl = _DECL.match(header)
        if not decl or decl[2] != _parts(self.span.key)[2]:
            return {}
        out = {"identifier": decl[2]}
        if sep and header.count("(") == header.count(")") and header.count("{") == header.count("}"):
            out["signature"] = header.strip()
            body = body.strip()
            if body:
                out["proof_term"] = body
                if _NAME.fullmatch(body) and body not in {"sorry", "admit", "by", "_"}:
                    out["direct_alias"] = body
        return out


class Snapshot:
    """One local snapshot. Caller supplies its repository and revision, not a model."""

    def __init__(self, root, repository, revision):
        self.root = Path(root).resolve(strict=True)
        if not self.root.is_dir() or not repository or not re.fullmatch("[0-9a-f]{40,64}", revision):
            raise ValueError("Expected project and pinned revision")
        self.repository = repository
        self.revision = revision

    def read(self, key, *, budget=_SPAN):
        if type(budget) is not int or not 1 <= budget <= _SPAN:
            raise ValueError("Invalid span budget")
        path, line, symbol = _parts(key)
        file = self.root
        for part in path.split("/"):
            file /= part
            if file.is_symlink():
                raise ValueError("Symlink in source path")
        if not file.is_file() or file.resolve().relative_to(self.root).as_posix() != path:
            raise ValueError("Not a source file")
        with file.open("rb") as stream:
            raw = stream.read(_FILE + 1)
        if len(raw) > _FILE:
            raise ValueError("File budget exceeded")
        source = raw.decode("utf-8")
        rows = source.splitlines(keepends=True)
        last = None
        for n, code in _lines(source):
            if n < line:
                continue
            if last is None:
                match = _DECL.match(code)
                if n != line or not match or match[2] != symbol:
                    raise ValueError("Source does not match declaration")
            elif _DECL.match(code) or _BOUNDARY.match(code) or code.startswith(("#", "@[", "import ", "/--")):
                break
            last = n
        if last is None:
            raise ValueError("Missing declaration")
        start = len("".join(rows[: line - 1]).encode())
        data = "".join(rows[line - 1 : last]).encode()
        truncated = len(data) > budget
        text = data[:budget].decode("utf-8", "ignore")
        part = text.encode()
        span = Span(
            self.repository,
            self.revision,
            key,
            _digest(raw),
            start,
            start + len(part),
            line,
            line + max(0, len(text.splitlines()) - 1),
            _digest(part),
            truncated,
        )
        return Evidence(span, text)

    def reload(self, partial, *, max_bytes=_SPAN):
        """Refetch a complete declaration only if the previous source prefix is still identical."""
        old = partial.span
        if not old.truncated or old.repository != self.repository or old.revision != self.revision:
            raise ValueError("Expected clipped evidence from this snapshot")
        full = self.read(old.key, budget=max_bytes)
        width = old.end - old.start
        prefix = full.text.encode()[:width]
        if (
            full.span.truncated
            or full.span.file_sha256 != old.file_sha256
            or full.span.start != old.start
            or width != len(partial.text.encode())
            or prefix != partial.text.encode()
            or old.sha256 != _digest(prefix)
        ):
            raise ValueError("Changed source or insufficient continuation budget")
        return full

    def verify(self, span):
        if span.repository != self.repository or span.revision != self.revision or span.truncated:
            return None
        try:
            actual = self.read(span.key)
        except (ValueError, OSError):
            return None
        return actual if actual.span == span else None


@dataclass(frozen=True)
class Claim:
    id: str
    rule: str
    expected: str
    source: str
    premises: tuple[str, ...] = ()


def check(snapshot, claims, visible):
    """Evaluate equalities over normalized source fields, with bounded ordered dependencies.

    Premises are necessary conditions only. An exact literal match cannot establish
    mathematical equivalence or validate a natural-language conclusion.
    """
    if not 1 <= len(claims) <= _MAX_STEPS:
        raise ValueError("Invalid number of steps")
    depth, results, cache = {}, {}, {}
    for c in claims:
        if not isinstance(c, Claim) or not isinstance(c.id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", c.id):
            raise ValueError("Invalid claim")
        if c.id in results or not isinstance(c.rule, str) or c.rule not in _RULES:
            raise ValueError("Unknown rule or duplicate step")
        if not isinstance(c.expected, str) or not c.expected.strip() or len(c.expected) > 4096:
            raise ValueError("Invalid literal")
        if not isinstance(c.source, str) or not re.fullmatch("[a-f0-9]{64}", c.source):
            raise ValueError("Invalid source reference")
        if (
            not isinstance(c.premises, tuple)
            or len(c.premises) > _MAX_STEPS
            or any(not isinstance(p, str) or p not in results for p in c.premises)
        ):
            raise ValueError("Unknown, cyclic or forward dependency")
        depth[c.id] = 1 + max((depth[p] for p in c.premises), default=0)
        if depth[c.id] > _MAX_DEPTH:
            raise ValueError("Exceeded depth budget")
        missing = [p for p in c.premises if results[p]["verdict"] != "supported"]
        if c.source not in cache:
            span = visible.get(c.source)
            evidence = snapshot.verify(span) if isinstance(span, Span) and span.id == c.source else None
            cache[c.source] = evidence.facts() if evidence else {}
        observed = cache[c.source].get(c.rule)
        if missing or observed is None:
            verdict = "insufficient_evidence"
        else:
            verdict = "supported" if observed == c.expected else "contradicted"
        results[c.id] = dict(
            **asdict(c),
            verdict=verdict,
            unresolved=missing + ([c.source] if observed is None else []),
            verification_scope="lexical_source_only",
            answer_verified=False,
        )
    return results
