"""Bounded evidence snippet extraction for slice query results.

Snippets are the human-readable proof layer of the slice: every ranked result
carries the source lines it is based on, read deterministically from the
repository tree with hard line/character caps and path-traversal guards.
"""

from __future__ import annotations

from pathlib import Path

SNIPPET_MAX_LINES = 40
SNIPPET_MAX_CHARS = 4_000
EXCERPT_MAX_LINES = 20
EXCERPT_MAX_CHARS = 2_000


class SliceEvidenceError(ValueError):
    """Bounded evidence failure (missing file or path outside the repository)."""


def extract_snippet(repo_root: str | Path, file: str, line_start: int, line_end: int) -> dict[str, object] | None:
    """Return the bounded source snippet for one line range, or ``None``.

    ``None`` signals a missing/unreadable file; callers skip the snippet
    instead of failing the whole query (evidence stays best-effort, bounded).
    """
    lines = _read_lines(repo_root, file)
    if lines is None:
        return None
    return _format_lines(file, lines, line_start, line_end)


def _format_lines(file, lines, line_start, line_end):
    start = max(1, int(line_start))
    end = max(start, int(line_end))
    selected = lines[start - 1 : min(end, start - 1 + SNIPPET_MAX_LINES)]
    truncated = min(len(lines), end) > start - 1 + SNIPPET_MAX_LINES
    text = "\n".join(f"{start + offset:>5}| {line}" for offset, line in enumerate(selected))
    if len(text) > SNIPPET_MAX_CHARS:
        text = text[:SNIPPET_MAX_CHARS]
        truncated = True
    return {
        "file": file,
        "line_start": start,
        "line_end": start + text.count("\n"),
        "text": text,
        "truncated": truncated,
    }


def read_excerpt(repo_root: str | Path, file: str) -> str:
    """Return the bounded head excerpt of one file (ranking content signal)."""
    lines = _read_lines(repo_root, file)
    if lines is None:
        return ""
    excerpt = "\n".join(lines[:EXCERPT_MAX_LINES])
    return excerpt[:EXCERPT_MAX_CHARS]


def _read_lines(repo_root: str | Path, file: str) -> list[str] | None:
    root = Path(repo_root).resolve()
    target = (root / str(file)).resolve()
    if not target.is_relative_to(root):
        raise SliceEvidenceError(f"codecompass_slice_path_outside_repo:{file}")
    if not target.is_file():
        return None
    try:
        content = target.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    return content.splitlines()


class QuerySources:
    """One read per file per request. Rank and quote the same verified bytes."""

    def __init__(self, root, digests):
        self.root = Path(root).resolve()
        self.digests = digests
        self.cache = {}
        self.stale = set()
        self.unverified = set()

    def lines(self, path):
        if path in self.cache:
            return self.cache[path]
        import hashlib

        from .manifest import read_repository_file

        try:
            raw, _ = read_repository_file(self.root, path)
            if raw is None:
                raise ValueError("not an indexed regular file")
            digest = self.digests.get(path)
            if digest and hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError("source changed")
            if not digest:
                self.unverified.add(path)
                self.cache[path] = None
                return None
            self.cache[path] = raw.decode("utf-8", errors="replace").splitlines()
        except (ValueError, OSError, RuntimeError):
            self.stale.add(path)
            self.cache[path] = None
        return self.cache[path]

    def excerpt(self, path):
        lines = self.lines(path) or []
        return "\n".join(lines[:EXCERPT_MAX_LINES])[:EXCERPT_MAX_CHARS]

    def snippet(self, path, start, end):
        lines = self.lines(path)
        if not lines or start > len(lines):
            return None
        row = _format_lines(path, lines, start, end)
        row["sha256"] = self.digests[path]
        return row
