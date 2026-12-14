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
    start = max(1, int(line_start))
    end = max(start, int(line_end))
    selected = lines[start - 1 : end]
    truncated = False
    if len(selected) > SNIPPET_MAX_LINES:
        selected = selected[:SNIPPET_MAX_LINES]
        truncated = True
    text = "\n".join(f"{start + offset:>5}| {line}" for offset, line in enumerate(selected))
    if len(text) > SNIPPET_MAX_CHARS:
        text = text[:SNIPPET_MAX_CHARS]
        truncated = True
    return {
        "file": file,
        "line_start": start,
        "line_end": start + len(selected) - 1,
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
