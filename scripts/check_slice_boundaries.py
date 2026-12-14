#!/usr/bin/env python3
"""Boundary gate for the CodeCompass repository (LOK-44).

Rule 1 — layer separation (always checked): the production packages
(``ananta_codecompass``, ``ananta_contracts``, ``codecompass_slice``,
``codecompass_mcp``) must not import from the Ananta hub/worker trees
(``agent.*``, ``worker.*``) or from web frameworks (``flask``, ``django``).
Imports inside ``try``/``except`` blocks are allowed as optional host
integrations: the kernel's worker visual-metrics sidecar, for example, must
degrade gracefully in standalone (git-submodule) operation.

Rule 2 — kernel parity (checked when an Ananta tree is discoverable): the
vendored kernel and the contracts subset stay byte-identical to their Ananta
originals while the Ananta repository is still the upstream (see
``docs/submodule-integration.md`` and ``scripts/sync_kernel_from_ananta.py``).
Without a discoverable Ananta tree the parity rule is reported as skipped.

Baseline — ``reports/slice-boundary-baseline.txt`` documents reviewed
exceptions (layer exemptions and parity divergences) with justifications.
The gate ratchets: stale entries (no longer needed) fail the gate so the
baseline shrinks with the code instead of accreting debt.

Exit code: 0 when no violation is found, 1 otherwise.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

FORBIDDEN_IMPORT_ROOTS = frozenset({"agent", "worker", "flask", "django"})
GUARDED_PACKAGES = ("ananta_codecompass", "ananta_contracts", "codecompass_slice", "codecompass_mcp")
KERNEL_PARITY_ITEMS = (
    "ananta_codecompass",
    "ananta_contracts/codecompass_graph_limits.py",
    "ananta_contracts/codecompass_semantic_partitions.py",
)
ANANTA_MARKER = ("ananta_codecompass", "graph_store.py")
ANANTA_ROOT_ENV = "ANANTA_ROOT"
ANANTA_CANDIDATE_ROOTS = ("../ananta-dev", "../ananta", "ananta-dev", "ananta")
BASELINE_RELPATH = "reports/slice-boundary-baseline.txt"


@dataclass(frozen=True, slots=True)
class BoundaryViolation:
    """One structured gate finding (syntax findings carry no import root)."""

    path: str
    root: str
    message: str

    def __str__(self) -> str:
        return self.message


@dataclass(slots=True)
class BoundaryBaseline:
    """Parsed slice-boundary baseline (see ``BASELINE_RELPATH``)."""

    layer_exemptions: dict[tuple[str, str], str] = field(default_factory=dict)
    parity_exemptions: dict[str, str] = field(default_factory=dict)
    parse_violations: list[str] = field(default_factory=list)


def iter_guarded_files(repo_root: Path) -> list[Path]:
    files: list[Path] = []
    for package in GUARDED_PACKAGES:
        package_dir = repo_root / package
        if not package_dir.is_dir():
            continue
        files.extend(
            sorted(
                path
                for path in package_dir.rglob("*.py")
                if "__pycache__" not in path.parts
            )
        )
    return files


def _optional_import_ids(tree: ast.AST) -> set[int]:
    optional_ids: set[int] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Try):
            continue
        branch_nodes: list[ast.AST] = [*node.body, *node.handlers, *node.orelse, *node.finalbody]
        for handler in node.handlers:
            branch_nodes.extend(handler.body)
        for branch in branch_nodes:
            for descendant in ast.walk(branch):
                optional_ids.add(id(descendant))
    return optional_ids


def scan_source_violations(*, path: str, source: str) -> list[BoundaryViolation]:
    """Structured findings for one Python source (AST-based, optional-aware)."""
    try:
        tree = ast.parse(source, filename=path)
    except SyntaxError as exc:
        return [
            BoundaryViolation(
                path=path,
                root="",
                message=f"{path}: syntax_error:{exc.msg}@line{exc.lineno}",
            )
        ]

    optional_ids = _optional_import_ids(tree)
    violations: list[BoundaryViolation] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            module = node.module or ""
            roots = [module.split(".", 1)[0]] if module else []
        elif isinstance(node, ast.Import):
            roots = [alias.name.split(".", 1)[0] for alias in node.names]
        else:
            continue
        for root in roots:
            if root not in FORBIDDEN_IMPORT_ROOTS:
                continue
            if id(node) in optional_ids:
                continue
            violations.append(
                BoundaryViolation(
                    path=path,
                    root=root,
                    message=(
                        f"{path}:{getattr(node, 'lineno', 0)}: forbidden import root '{root}' "
                        f"(forbidden roots: {sorted(FORBIDDEN_IMPORT_ROOTS)}; "
                        "optional imports must stay inside try/except)"
                    ),
                )
            )
    return violations


def scan_source(*, path: str, source: str) -> list[str]:
    """Return violation messages for one Python source."""
    return [str(item) for item in scan_source_violations(path=path, source=source)]


def load_baseline(repo_root: Path) -> BoundaryBaseline:
    """Parse ``reports/slice-boundary-baseline.txt``; malformed lines are findings."""
    baseline = BoundaryBaseline()
    baseline_path = repo_root / BASELINE_RELPATH
    if not baseline_path.is_file():
        return baseline
    for lineno, raw_line in enumerate(baseline_path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        entry, separator, justification = line.partition(" -- ")
        if not separator or not justification.strip():
            baseline.parse_violations.append(
                f"{BASELINE_RELPATH}:{lineno}: baseline entry needs a justification after ' -- '"
            )
            continue
        parts = entry.split()
        kind = parts[0].rstrip(":") if parts else ""
        if kind == "layer" and len(parts) == 3:
            baseline.layer_exemptions[(parts[1], parts[2])] = justification.strip()
        elif kind == "parity" and len(parts) == 2:
            baseline.parity_exemptions[parts[1]] = justification.strip()
        else:
            baseline.parse_violations.append(
                f"{BASELINE_RELPATH}:{lineno}: malformed baseline entry '{entry}' "
                "(expected 'layer: <path> <root> -- <justification>' or 'parity: <path> -- <justification>')"
            )
    return baseline


def check_boundaries(repo_root: Path, baseline: BoundaryBaseline | None = None) -> list[str]:
    """Layer-separation findings for the whole repository, baseline applied."""
    baseline = baseline if baseline is not None else load_baseline(repo_root)
    violations: list[BoundaryViolation] = []
    suppressed: set[tuple[str, str]] = set()
    for path in iter_guarded_files(repo_root):
        relative = path.relative_to(repo_root).as_posix()
        for violation in scan_source_violations(path=relative, source=path.read_text(encoding="utf-8")):
            if (violation.path, violation.root) in baseline.layer_exemptions:
                suppressed.add((violation.path, violation.root))
                continue
            violations.append(violation)

    findings = list(baseline.parse_violations)
    findings.extend(str(item) for item in violations)
    findings.extend(_stale_layer_findings(repo_root, baseline, used=suppressed))
    return sorted(findings)


def _stale_layer_findings(repo_root: Path, baseline: BoundaryBaseline, *, used: set[tuple[str, str]]) -> list[str]:
    findings: list[str] = []
    for (relative, root), justification in sorted(baseline.layer_exemptions.items()):
        target = repo_root / relative
        still_needed = (relative, root) in used
        if not still_needed and target.is_file():
            still_needed = any(
                item.root == root
                for item in scan_source_violations(path=relative, source=target.read_text(encoding="utf-8"))
            )
        if not still_needed:
            findings.append(
                f"{BASELINE_RELPATH}: stale layer entry '{relative}' root '{root}' "
                f"(no matching violation; justification: {justification})"
            )
    return findings


def discover_ananta_root(repo_root: Path, explicit: str | None = None) -> Path | None:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    env_value = os.environ.get(ANANTA_ROOT_ENV)
    if env_value:
        candidates.append(Path(env_value))
    candidates.extend(repo_root.joinpath(candidate) for candidate in ANANTA_CANDIDATE_ROOTS)
    candidates.extend(Path.cwd().joinpath(candidate) for candidate in ANANTA_CANDIDATE_ROOTS)
    for candidate in candidates:
        resolved = candidate.resolve()
        if (resolved / ANANTA_MARKER[0] / ANANTA_MARKER[1]).is_file():
            return resolved
    return None


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source_files(root: Path, relative_item: str) -> list[Path]:
    item = root / relative_item
    if item.is_dir():
        return sorted(path for path in item.rglob("*.py") if "__pycache__" not in path.parts)
    return [item] if item.is_file() else []


def check_kernel_parity(
    repo_root: Path,
    ananta_root: Path,
    baseline: BoundaryBaseline | None = None,
) -> list[str]:
    """Compare vendored kernel items byte-for-byte against the Ananta originals.

    Baseline ``parity:`` entries allow reviewed divergences; a divergence
    entry that is no longer needed (files byte-identical or missing) is
    reported as stale so the baseline shrinks with the code.
    """
    baseline = baseline if baseline is not None else load_baseline(repo_root)
    violations: list[str] = []
    seen_parity_paths: set[str] = set()
    for item in KERNEL_PARITY_ITEMS:
        vendored = {path.relative_to(repo_root).as_posix(): path for path in _source_files(repo_root, item)}
        upstream = {path.relative_to(ananta_root).as_posix(): path for path in _source_files(ananta_root, item)}
        for relative in sorted(set(vendored) | set(upstream)):
            if relative not in upstream:
                violations.append(f"parity: {relative} exists only in the CodeCompass repository")
            elif relative not in vendored:
                violations.append(f"parity: {relative} exists only in the Ananta repository ({ananta_root})")
            elif relative in baseline.parity_exemptions:
                seen_parity_paths.add(relative)
                if _sha256(vendored[relative]) == _sha256(upstream[relative]):
                    violations.append(
                        f"parity: stale exemption '{relative}' (files are byte-identical again; "
                        f"justification: {baseline.parity_exemptions[relative]})"
                    )
            elif _sha256(vendored[relative]) != _sha256(upstream[relative]):
                violations.append(f"parity: {relative} differs from the Ananta original")
    for relative in sorted(set(baseline.parity_exemptions) - seen_parity_paths):
        violations.append(
            f"parity: stale exemption '{relative}' (file not part of the parity comparison; "
            f"justification: {baseline.parity_exemptions[relative]})"
        )
    return sorted(violations)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CodeCompass slice boundary gate")
    parser.add_argument("--repo-root", default=None, help="repository root (default: parent of scripts/)")
    parser.add_argument("--ananta-root", default=None, help="explicit Ananta checkout for the parity rule")
    parser.add_argument("--skip-parity", action="store_true", help="only run the layer-separation rule")
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve() if args.repo_root else Path(__file__).resolve().parents[1]
    baseline = load_baseline(repo_root)
    violations: list[Any] = check_boundaries(repo_root, baseline=baseline)
    for violation in violations:
        print(f"VIOLATION {violation}")

    if args.skip_parity:
        print("parity: skipped by flag")
    else:
        ananta_root = discover_ananta_root(repo_root, args.ananta_root)
        if ananta_root is None:
            print("parity: skipped (no Ananta tree discoverable)")
        else:
            parity_violations = check_kernel_parity(repo_root, ananta_root, baseline=baseline)
            for violation in parity_violations:
                print(f"VIOLATION {violation}")
            violations.extend(parity_violations)

    if violations:
        print(f"check_slice_boundaries: {len(violations)} violation(s)")
        return 1
    baselined = len(baseline.layer_exemptions) + len(baseline.parity_exemptions)
    print(
        f"check_slice_boundaries: OK ({len(iter_guarded_files(repo_root))} guarded files, "
        f"{baselined} baselined exemption(s), no violations)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
