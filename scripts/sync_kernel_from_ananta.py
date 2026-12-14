#!/usr/bin/env python3
"""Transition tool: sync the vendored CodeCompass kernel from an Ananta checkout.

While the Ananta repository is still the upstream for ``ananta_codecompass/``
(the L1 shared graph kernel) and the codecompass contracts subset, this script
copies the declared items from an Ananta tree into the CodeCompass repository
so both trees stay consistent (``scripts/check_slice_boundaries.py`` enforces
byte parity when an Ananta tree is discoverable).

After the cutover described in ``docs/submodule-integration.md`` the
CodeCompass repository becomes the single source of truth and this tool is
retired.

Usage:
    python3 scripts/sync_kernel_from_ananta.py --ananta-root /path/to/ananta [--dry-run] [--prune]
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import sys
from pathlib import Path

KERNEL_SYNC_ITEMS = (
    "ananta_codecompass",
    "ananta_contracts/codecompass_graph_limits.py",
    "ananta_contracts/codecompass_semantic_partitions.py",
)
ANANTA_MARKER = ("ananta_codecompass", "graph_store.py")
ANANTA_ROOT_ENV = "ANANTA_ROOT"
ANANTA_CANDIDATE_ROOTS = ("../ananta-dev", "../ananta", "ananta-dev", "ananta")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source_files(root: Path, relative_item: str) -> list[Path]:
    item = root / relative_item
    if item.is_dir():
        return sorted(path for path in item.rglob("*.py") if "__pycache__" not in path.parts)
    return [item] if item.is_file() else []


def discover_ananta_root(explicit: str | None = None) -> Path | None:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    env_value = os.environ.get(ANANTA_ROOT_ENV)
    if env_value:
        candidates.append(Path(env_value))
    repo_root = Path(__file__).resolve().parents[1]
    candidates.extend(repo_root.joinpath(candidate) for candidate in ANANTA_CANDIDATE_ROOTS)
    candidates.extend(Path.cwd().joinpath(candidate) for candidate in ANANTA_CANDIDATE_ROOTS)
    for candidate in candidates:
        resolved = candidate.resolve()
        if (resolved / ANANTA_MARKER[0] / ANANTA_MARKER[1]).is_file():
            return resolved
    return None


def sync_kernel(
    *,
    repo_root: Path,
    ananta_root: Path,
    dry_run: bool,
    prune: bool,
) -> list[str]:
    """Copy declared kernel items; return a deterministic action report."""
    actions: list[str] = []
    for item in KERNEL_SYNC_ITEMS:
        upstream_files = {
            path.relative_to(ananta_root).as_posix(): path for path in _source_files(ananta_root, item)
        }
        repo_files = {
            path.relative_to(repo_root).as_posix(): path for path in _source_files(repo_root, item)
        }
        for relative in sorted(upstream_files):
            source = upstream_files[relative]
            target = repo_root / relative
            if relative not in repo_files:
                actions.append(f"{'WOULD-COPY' if dry_run else 'COPY'} {relative} (new)")
                if not dry_run:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, target)
            elif _sha256(source) != _sha256(repo_files[relative]):
                actions.append(f"{'WOULD-UPDATE' if dry_run else 'UPDATE'} {relative} (content differs)")
                if not dry_run:
                    shutil.copyfile(source, target)
        if prune:
            for relative in sorted(set(repo_files) - set(upstream_files)):
                actions.append(f"{'WOULD-PRUNE' if dry_run else 'PRUNE'} {relative} (missing upstream)")
                if not dry_run:
                    repo_files[relative].unlink()
    if not actions:
        actions.append("OK: kernel already in sync")
    return actions


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sync the vendored CodeCompass kernel from an Ananta checkout")
    parser.add_argument("--ananta-root", default=None, help="explicit Ananta checkout (else $ANANTA_ROOT / auto-discovery)")
    parser.add_argument("--repo-root", default=None, help="CodeCompass repository root (default: parent of scripts/)")
    parser.add_argument("--dry-run", action="store_true", help="report actions without writing")
    parser.add_argument("--prune", action="store_true", help="remove vendored files that no longer exist upstream")
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve() if args.repo_root else Path(__file__).resolve().parents[1]
    ananta_root = discover_ananta_root(args.ananta_root)
    if ananta_root is None:
        print("sync_kernel: no Ananta tree discoverable (use --ananta-root)", file=sys.stderr)
        return 1
    print(f"sync_kernel: ananta={ananta_root} repo={repo_root} dry_run={args.dry_run} prune={args.prune}")
    for action in sync_kernel(repo_root=repo_root, ananta_root=ananta_root, dry_run=args.dry_run, prune=args.prune):
        print(action)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
