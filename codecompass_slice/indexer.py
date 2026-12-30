"""Orchestrate the slice indexing pipeline: snapshot -> symbols -> records -> store.

``RepositoryIndexer`` is the single owner of the write path. It never imports
hub or worker code; the optional worker-visual-metrics sidecar inside the
kernel degrades gracefully in standalone operation (see
``reports/slice-boundary-baseline.txt``).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ananta_codecompass.graph_store import CodeCompassGraphStore

from .blood_symbols import link_blood_modules, parse_blood_module
from .incremental import AnalysisCache
from .lean_symbols import link_lean_modules, parse_lean_module
from .manifest import RepositorySnapshot, SnapshotFile, manifest_payload, read_repository_file, scan_repository
from .polyglot import LANGUAGES, link, parse_file
from .python_symbols import PYTHON_LANGUAGE, _analyze_module, graph_imports, link_python_modules
from .records import build_slice_records

SLICE_INDEX_SUMMARY_SCHEMA = "codecompass.slice.index_summary.v1"


@dataclass(frozen=True, slots=True)
class SliceIndexResult:
    """Deterministic result of one indexing run."""

    manifest_hash: str
    diagnostics: dict[str, Any]
    summary: dict[str, Any]

    def as_payload(self) -> dict[str, Any]:
        return {
            "schema": SLICE_INDEX_SUMMARY_SCHEMA,
            "manifest_hash": self.manifest_hash,
            "diagnostics": self.diagnostics,
            "summary": self.summary,
        }


class RepositoryIndexer:
    """Index one repository tree into a CodeCompass graph artifact."""

    def __init__(
        self,
        *,
        repo_root: str | Path,
        index_path: str | Path,
        manifest_path: str | Path | None = None,
        store: CodeCompassGraphStore | None = None,
        max_artifact_bytes: int | None = None,
    ) -> None:
        self._repo_root = Path(repo_root)
        self._index_path = Path(index_path)
        self._cache_path = self._index_path.with_suffix(".analysis-cache.json")
        self._manifest_path = (
            Path(manifest_path)
            if manifest_path is not None
            else self._index_path.with_name(f"{self._index_path.stem}.manifest.json")
        )
        if self._cache_path.absolute() in {self._index_path.absolute(), self._manifest_path.absolute()}:
            raise ValueError("codecompass_slice_cache_path_conflict")
        self._store = store or CodeCompassGraphStore(
            index_path=self._index_path,
            max_artifact_bytes=max_artifact_bytes,
        )

    @property
    def manifest_path(self) -> Path:
        return self._manifest_path

    @property
    def cache_path(self) -> Path:
        return self._cache_path

    def index(self, *, incremental: bool = True) -> SliceIndexResult:
        """Run the full pipeline and persist index + manifest artifacts."""
        snapshot = scan_repository(
            self._repo_root, exclude_paths=(self._index_path, self._manifest_path, self._cache_path)
        )
        cache = AnalysisCache(self._cache_path, enabled=incremental)
        python_modules, lean_modules, adapters = {}, {}, {}
        blood_modules = {}
        supported = set(LANGUAGES) | {PYTHON_LANGUAGE, "lean", "blood"}
        for file in snapshot.files:
            if file.language not in supported:
                continue
            # Recheck source identity on hits too. Parsing is optional, snapshot integrity isn't.
            source = self._read_source(file)
            result = cache.analyze(file, lambda f=file, text=source: _parse(f.path, f.language, text))
            if file.language == PYTHON_LANGUAGE:
                python_modules[file.path], adapter = result
                if adapter is not None:
                    adapters[file.path] = adapter
            elif file.language == "lean":
                lean_modules[file.path] = result
            elif file.language == "blood":
                blood_modules[file.path] = result
            else:
                adapters[file.path] = result
        symbol_index = link_python_modules(python_modules)
        records = build_slice_records(snapshot, graph_imports(symbol_index))
        lean = link_lean_modules(lean_modules)
        records.extend(lean)
        blood, unresolved = link_blood_modules(blood_modules)
        records.extend(blood)
        blood_count = sum(len(m["symbols"]) for m in blood_modules.values())
        blood_calls = sum(row.get("type") == "calls_probable_target" for row in blood)
        extra, stats = link(adapters, python_index=symbol_index, lean_records=lean)
        records.extend(extra)
        lean_count = sum(row.get("type") == "contains" for row in lean)
        diagnostics = self._store.rebuild_from_output_records(
            records=records,
            manifest_hash=snapshot.manifest_hash,
        )
        summary = {
            "polyglot": stats,
            "repo_root": str(self._repo_root),
            "index_path": str(self._index_path),
            "file_count": snapshot.file_count,
            "skipped_count": len(snapshot.skipped),
            "python_module_count": len(symbol_index.modules_by_file),
            "lean_module_count": len(lean_modules),
            "lean_symbol_count": lean_count,
            "lean_reference_count": sum(row.get("type") == "references" for row in lean),
            "blood_module_count": len(blood_modules),
            "blood_symbol_count": blood_count,
            "symbol_count": lean_count + blood_count
            + stats.get("symbol_count", 0)
            + sum(len(analysis.symbols) for analysis in symbol_index.modules_by_file.values()),
            "call_edge_count": blood_calls + stats.get("call_edge_count", 0)
            + sum(len(edges) for edges in symbol_index.call_edges_by_file.values()),
            "unresolved_call_sites": unresolved + symbol_index.unresolved_call_sites
            + stats.get("unresolved_call_sites", 0),
            "parse_errors": list(symbol_index.parse_errors) + [
                error for module in blood_modules.values() for error in module["errors"]
            ],
            "record_count": len(records),
        }
        counts = stats.get("contract_issue_counts", {})
        errors = len(summary["parse_errors"]) + len(stats.get("parse_errors", []))
        ambiguous = counts.get("ambiguous_route", 0)
        invalid = counts.get("invalid_bridge", 0)
        summary["quality"] = {
            "passed": not (errors or ambiguous or invalid),
            "parse_errors": errors,
            "ambiguous_routes": ambiguous,
            "invalid_bridges": invalid,
            "unresolved_routes": counts.get("unresolved_route", 0),
        }
        self._write_manifest(snapshot, summary)
        summary["incremental"] = cache.commit()
        return SliceIndexResult(
            manifest_hash=snapshot.manifest_hash,
            diagnostics=dict(diagnostics),
            summary=summary,
        )

    def _read_source(self, file: SnapshotFile) -> str:
        raw, _ = read_repository_file(self._repo_root, file.path)
        if raw is None or len(raw) != file.size_bytes or hashlib.sha256(raw).hexdigest() != file.sha256:
            raise ValueError(f"codecompass_slice_snapshot_changed:{file.path}")
        return raw.decode("utf-8")

    def _write_manifest(self, snapshot: RepositorySnapshot, summary: dict[str, Any]) -> None:
        self._manifest_path.parent.mkdir(parents=True, exist_ok=True)
        payload = manifest_payload(snapshot)
        payload["analysis"] = {key: summary[key] for key in ("parse_errors", "polyglot", "unresolved_call_sites")}
        temp_path = self._manifest_path.with_name(f".{self._manifest_path.name}.tmp")
        temp_path.write_text(
            json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
            encoding="utf-8",
        )
        temp_path.replace(self._manifest_path)


def _parse(path: str, language: str, source: str) -> Any:
    if language == "blood":
        return parse_blood_module(path, source)
    if language == "lean":
        return parse_lean_module(path, source)
    adapter = parse_file(path, language, source) if language in LANGUAGES else None
    if language == PYTHON_LANGUAGE:
        return _analyze_module(file=path, source=source), adapter
    return adapter
