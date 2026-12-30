"""Deterministic repository snapshot (identity) for the CodeCompass slice.

The snapshot owns file enumeration, per-file content hashing and the
repository-level ``manifest_hash``. It is the evidence identity of every
slice artifact: the same tree always yields the same hash.
"""

from __future__ import annotations

import hashlib
import os
import stat
from collections.abc import Iterable
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

SLICE_MANIFEST_SCHEMA = "codecompass.slice.manifest.v1"

SKIP_DIRECTORY_NAMES = frozenset(
    {
        ".git",
        ".aws",
        ".azure",
        ".cache",
        ".codecompass",
        ".gradle",
        ".next",
        ".nuxt",
        ".ssh",
        ".terraform",
        ".turbo",
        "target",
        "coverage",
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
        ".a",
        ".class",
        ".jar",
        ".o",
        ".obj",
        ".olean",
        ".ilean",
        ".wasm",
        ".zst",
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
    ".c": "c", ".h": "c", ".cpp": "cpp", ".cc": "cpp", ".cxx": "cpp",
    ".hpp": "cpp", ".hh": "cpp", ".hxx": "cpp", ".go": "go",
    ".mjs": "javascript", ".cjs": "javascript", ".mts": "typescript", ".cts": "typescript",
    ".java": "java",
    ".js": "javascript",
    ".jsx": "javascript",
    ".json": "json",
    ".lean": "lean",
    ".blood": "blood",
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
    if path == "codecompass.bridges.json":
        return "bridge"
    lowered = str(path).lower()
    for suffix, language in LANGUAGE_BY_SUFFIX.items():
        if lowered.endswith(suffix):
            return language
    return DEFAULT_LANGUAGE


_SECRET_FILES = frozenset(
    {
        ".env",
        ".netrc",
        ".npmrc",
        ".pypirc",
        ".git-credentials",
        "credentials.json",
        "credentials",
        "auth.json",
        "secrets.json",
        "secrets.yaml",
        "secrets.yml",
        "id_rsa",
        "id_ed25519",
        "id_ecdsa",
        "id_dsa",
        "service-account.json",
    }
)
_SECRET_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".jks", ".keystore", ".env")
_IGNORE_FILES = (".gitignore", ".codecompassignore")


def _deny_reason(name: str) -> str | None:
    lower = name.lower()
    if lower.startswith(".env.") and lower not in {".env.example", ".env.sample", ".env.template"}:
        return "sensitive_name"
    if lower in _SECRET_FILES or lower.endswith(_SECRET_SUFFIXES):
        return "sensitive_name"
    if lower == ".git" or lower.endswith(
        ("codecompass-graph.json", "codecompass-graph.manifest.json", ".analysis-cache.json")
    ):
        return "generated_artifact"
    if Path(lower).suffix in SKIP_FILE_SUFFIXES:
        return "skipped_suffix"
    return None


@dataclass(frozen=True, slots=True)
class _Rule:
    depth: int
    pattern: tuple[str, ...]
    negated: bool
    directories_only: bool
    basename_only: bool

    def matches(self, parts: tuple[str, ...], directory: bool) -> bool:
        if self.directories_only and not directory:
            return False
        if self.basename_only:
            return fnmatchcase(parts[-1], self.pattern[0])
        path = parts[self.depth :]
        # Segment-wise matching keeps * within one directory. A double star
        # consumes zero or more segments, except a trailing /** needs a child.
        positions = {0}
        for index, pattern in enumerate(self.pattern):
            if pattern == "**":
                first = min(positions) + int(index == len(self.pattern) - 1)
                positions = set(range(first, len(path) + 1))
            else:
                positions = {i + 1 for i in positions if i < len(path) and fnmatchcase(path[i], pattern)}
            if not positions:
                return False
        return len(path) in positions


def _rules(content: bytes, depth: int) -> Iterable[_Rule]:
    for line in content.decode("utf-8-sig").splitlines():
        line = line.rstrip()
        if not line or line.startswith("#"):
            continue
        negated = line.startswith("!")
        if negated:
            line = line[1:]
        if line.startswith(("\\#", "\\!")):
            line = line[1:]
        directories_only = line.endswith("/")
        line = line.rstrip("/")
        if line:
            yield _Rule(depth, tuple(line.lstrip("/").split("/")), negated, directories_only, "/" not in line)


def _ignored(parts: tuple[str, ...], directory: bool, rules: tuple[_Rule, ...]) -> bool:
    for rule in reversed(rules):
        if rule.matches(parts, directory):
            return not rule.negated
    return False


def _read_file(path: Path, parent_fd: int | None) -> tuple[bytes | None, str]:
    """Bound reads even during file growth. Pin parent and leaf on POSIX."""
    name = path if parent_fd is None else path.name
    try:
        info = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
    except OSError:
        return None, "stat_failed"
    if stat.S_ISLNK(info.st_mode):
        return None, "symlink"
    if not stat.S_ISREG(info.st_mode):
        return None, "not_regular"
    if info.st_size > MAX_SNAPSHOT_FILE_BYTES:
        return None, "file_too_large"
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    try:
        fd = os.open(name, flags, dir_fd=parent_fd)
        with os.fdopen(fd, "rb") as stream:
            opened = os.fstat(fd)
            if not stat.S_ISREG(opened.st_mode) or not os.path.samestat(info, opened):
                return None, "changed_during_scan"
            content = stream.read(MAX_SNAPSHOT_FILE_BYTES + 1)
            final = os.fstat(fd)
    except OSError:
        return None, "read_failed"
    if len(content) > MAX_SNAPSHOT_FILE_BYTES:
        return None, "file_too_large"
    if info.st_size != len(content) or final.st_size != len(content) or final.st_mtime_ns != info.st_mtime_ns:
        return None, "changed_during_scan"
    if b"\0" in content:
        return None, "binary_or_undecodable"
    try:
        content.decode("utf-8")
    except UnicodeDecodeError:
        return None, "binary_or_undecodable"
    return content, ""


def _is_link(path: Path) -> bool:
    return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())


def read_repository_file(root: str | Path, relative_path: str) -> tuple[bytes | None, str]:
    """Re-open a snapshot path, refusing links even after a directory swap.

    The caller must compare the returned bytes with the original snapshot hash.
    POSIX descriptors pin each ancestor. On platforms without openat, check
    ancestors explicitly before performing the leaf identity check.
    """
    base = Path(root)
    relative = Path(relative_path)
    if relative.anchor or ".." in relative.parts or not relative.parts:
        return None, "invalid_path"
    if _is_link(base):
        return None, "symlink"
    if os.open not in os.supports_dir_fd or not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
        current = base
        for part in relative.parts[:-1]:
            current /= part
            if _is_link(current):
                return None, "symlink"
        return _read_file(base / relative, None)

    flags = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY
    fd = None
    try:
        fd = os.open(base, flags)
        for part in relative.parts[:-1]:
            next_fd = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        return _read_file(relative, fd)
    except OSError:
        return None, "read_failed"
    finally:
        if fd is not None:
            os.close(fd)


def _walk(root: Path):
    def fail(error: OSError) -> None:
        raise ValueError("codecompass_slice_directory_unreadable") from error

    if hasattr(os, "fwalk"):
        yield from os.fwalk(root, topdown=True, follow_symlinks=False, onerror=fail)
    else:
        for folder, dirs, names in os.walk(root, topdown=True, followlinks=False, onerror=fail):
            yield folder, dirs, names, None


def scan_repository(
    repo_root: str | Path,
    *,
    exclude_paths: Iterable[str | Path] = (),
) -> RepositorySnapshot:
    """Scan a deterministic repository snapshot without following symbolic links.

    Nested .gitignore and .codecompassignore files provide ordered, case-sensitive
    path globs, **, directory patterns, comments and ! exceptions. Pruned parents
    and built-in exclusions cannot be restored by a descendant rule. Local or
    global git settings are never read. Extra output paths are relative to the
    caller's working directory, like the indexer's index_path.
    """
    root = Path(repo_root)
    if _is_link(root) or not root.is_dir():
        raise ValueError(f"codecompass_slice_repo_not_found:{root}")
    absolute_root = Path(os.path.abspath(root))
    excluded = set()
    for path in exclude_paths:
        target = Path(os.path.abspath(path))
        if target.is_relative_to(absolute_root):
            excluded.add(target.relative_to(absolute_root).as_posix())

    files: list[SnapshotFile] = []
    skipped: list[SkippedFile] = []
    inherited: dict[Path, tuple[_Rule, ...]] = {root: ()}
    for folder, dirs, names, parent_fd in _walk(root):
        directory = Path(folder)
        base = directory.relative_to(root)
        rules = inherited.pop(directory, ())
        controls = {}
        for name in _IGNORE_FILES:
            if name not in names:
                continue
            content, reason = _read_file(directory / name, parent_fd)
            if reason == "symlink":
                continue
            if content is None:
                raise ValueError(f"codecompass_slice_ignore_unreadable:{(base / name).as_posix()}")
            controls[name] = content
            rules += tuple(_rules(content, len(base.parts)))
        keep = []
        for name in dirs:
            child = directory / name
            relative = base / name
            if name in SKIP_DIRECTORY_NAMES or name.endswith(".egg-info") or relative.as_posix() in excluded:
                continue
            if _is_link(child):
                skipped.append(SkippedFile(relative.as_posix(), "symlink"))
                continue
            if _ignored(relative.parts, True, rules):
                continue
            keep.append(name)
            inherited[child] = rules
        dirs[:] = sorted(keep)
        for name in sorted(names):
            path = base / name
            relative = path.as_posix()
            if relative in excluded or _ignored(path.parts, False, rules):
                continue
            reason = _deny_reason(name)
            if reason:
                skipped.append(SkippedFile(relative, reason))
                continue
            if name in controls:
                content = controls[name]
            else:
                content, reason = _read_file(directory / name, parent_fd)
                if content is None:
                    skipped.append(SkippedFile(relative, reason))
                    continue
            files.append(
                SnapshotFile(relative, hashlib.sha256(content).hexdigest(), len(content), language_for_path(relative))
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
