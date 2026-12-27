"""Deterministic repository snapshot (identity) for the CodeCompass slice.

The snapshot owns file enumeration, per-file content hashing and the
repository-level ``manifest_hash``. It is the evidence identity of every
slice artifact: the same tree always yields the same hash.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SLICE_MANIFEST_SCHEMA = "codecompass.slice.manifest.v1"

SKIP_DIRECTORY_NAMES = frozenset(
    {
        ".git",
        ".lake",
        ".hg",
        ".svn",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".tox",
        ".venv",
        "__pycache__",
        "build",
        "data",
        "dist",
        "node_modules",
        "venv",
    }
)
SKIP_FILE_SUFFIXES = frozenset(
    {
        ".bin",
        ".db",
        ".dll",
        ".dylib",
        ".exe",
        ".gz",
        ".jpg",
        ".jpeg",
        ".gif",
        ".lock",
        ".pdf",
        ".png",
        ".pyd",
        ".pyc",
        ".pyo",
        ".so",
        ".sqlite",
        ".tar",
        ".whl",
        ".zip",
    }
)
LANGUAGE_BY_SUFFIX = {
    ".java": "java",
    ".js": "javascript",
    ".jsx": "javascript",
    ".json": "json",
    ".lean": "lean",
    ".md": "markdown",
    ".py": "python",
    ".rst": "restructuredtext",
    ".sh": "shell",
    ".toml": "toml",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".txt": "text",
    ".yaml": "yaml",
    ".yml": "yaml",
}
DEFAULT_LANGUAGE = "text"

MAX_SNAPSHOT_FILES = 20_000
MAX_SNAPSHOT_FILE_BYTES = 1024 * 1024


@dataclass(frozen=True, slots=True)
class SnapshotFile:
    """One admitted snapshot file with its content identity."""

    path: str
    sha256: str
    size_bytes: int
    language: str


@dataclass(frozen=True, slots=True)
class SkippedFile:
    """One deliberately skipped file plus the bounded reason."""

    path: str
    reason: str


@dataclass(frozen=True, slots=True)
class RepositorySnapshot:
    """Immutable, deterministically ordered snapshot of a repository tree."""

    repo_root: str
    manifest_hash: str
    files: tuple[SnapshotFile, ...]
    skipped: tuple[SkippedFile, ...]

    @property
    def file_count(self) -> int:
        return len(self.files)


def language_for_path(path: str) -> str:
    """Map a repository-relative path to its declared slice language."""
    lowered = str(path).lower()
    for suffix, language in LANGUAGE_BY_SUFFIX.items():
        if lowered.endswith(suffix):
            return language
    return DEFAULT_LANGUAGE


def scan_repository(repo_root: str | Path) -> RepositorySnapshot:
    """Scan ``repo_root`` into a deterministic snapshot.

    Enumeration is sorted by relative POSIX path. Binary or undecodable files
    and files above the size cap are skipped with an explicit reason instead of
    failing the scan. The manifest hash is content-addressed over the sorted
    ``(path, sha256)`` pairs, so re-indexing an unchanged tree is stable.
    """
    root = Path(repo_root)
    if not root.is_dir():
        raise ValueError(f"codecompass_slice_repo_not_found:{root}")

    files: list[SnapshotFile] = []
    skipped: list[SkippedFile] = []
    for candidate in sorted(root.rglob("*"), key=lambda item: _relative_posix(item, root)):
        relative = _relative_posix(candidate, root)
        if not candidate.is_file():
            continue
        if any(part in SKIP_DIRECTORY_NAMES for part in candidate.relative_to(root).parts[:-1]):
            continue
        if candidate.suffix.lower() in SKIP_FILE_SUFFIXES:
            skipped.append(SkippedFile(relative, "skipped_suffix"))
            continue
        try:
            size_bytes = candidate.stat().st_size
        except OSError:
            skipped.append(SkippedFile(relative, "stat_failed"))
            continue
        if size_bytes > MAX_SNAPSHOT_FILE_BYTES:
            skipped.append(SkippedFile(relative, "file_too_large"))
            continue
        try:
            content = candidate.read_bytes()
        except OSError:
            skipped.append(SkippedFile(relative, "read_failed"))
            continue
        try:
            content.decode("utf-8")
        except UnicodeDecodeError:
            skipped.append(SkippedFile(relative, "binary_or_undecodable"))
            continue
        files.append(
            SnapshotFile(
                path=relative,
                sha256=hashlib.sha256(content).hexdigest(),
                size_bytes=size_bytes,
                language=language_for_path(relative),
            )
        )
        if len(files) > MAX_SNAPSHOT_FILES:
            raise ValueError("codecompass_slice_repo_too_large")

    files.sort(key=lambda item: item.path)
    skipped.sort(key=lambda item: item.path)
    manifest_hash = compute_manifest_hash(files)
    return RepositorySnapshot(
        repo_root=str(root),
        manifest_hash=manifest_hash,
        files=tuple(files),
        skipped=tuple(skipped),
    )


def compute_manifest_hash(files: tuple[SnapshotFile, ...] | list[SnapshotFile]) -> str:
    """Content-addressed repository identity over sorted (path, sha256) pairs."""
    joined = "\n".join(f"{item.path}\0{item.sha256}" for item in sorted(files, key=lambda entry: entry.path))
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()


def manifest_payload(snapshot: RepositorySnapshot) -> dict[str, Any]:
    """Serializable manifest record persisted next to the graph index."""
    return {
        "schema": SLICE_MANIFEST_SCHEMA,
        "repo_root": snapshot.repo_root,
        "manifest_hash": snapshot.manifest_hash,
        "file_count": snapshot.file_count,
        "files": [
            {
                "path": item.path,
                "sha256": item.sha256,
                "size_bytes": item.size_bytes,
                "language": item.language,
            }
            for item in snapshot.files
        ],
        "skipped": [{"path": item.path, "reason": item.reason} for item in snapshot.skipped],
    }


def _relative_posix(candidate: Path, root: Path) -> str:
    return candidate.relative_to(root).as_posix()
