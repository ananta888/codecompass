"""Orchestrate the slice indexing pipeline: snapshot -> symbols -> records -> store.

``RepositoryIndexer`` is the single owner of the write path. It never imports
hub or worker code; the optional worker-visual-metrics sidecar inside the
kernel degrades gracefully in standalone operation (see
``reports/slice-boundary-baseline.txt``).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ananta_codecompass.graph_store import CodeCompassGraphStore

from .lean_symbols import lean_records
from .manifest import RepositorySnapshot, manifest_payload, scan_repository
from .python_symbols import PYTHON_LANGUAGE, build_python_symbol_index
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
        self._manifest_path = (
            Path(manifest_path)
            if manifest_path is not None
            else self._index_path.with_name(f"{self._index_path.stem}.manifest.json")
        )
        self._store = store or CodeCompassGraphStore(
            index_path=self._index_path,
            max_artifact_bytes=max_artifact_bytes,
        )

    @property
    def manifest_path(self) -> Path:
        return self._manifest_path

    def index(self) -> SliceIndexResult:
        """Run the full pipeline and persist index + manifest artifacts."""
        snapshot = scan_repository(self._repo_root)
        symbol_index = build_python_symbol_index(self._read_sources(snapshot, PYTHON_LANGUAGE))
        records = build_slice_records(snapshot, symbol_index)
        lean_sources = self._read_sources(snapshot, "lean")
        lean = lean_records(lean_sources)
        records.extend(lean)
        lean_count = sum(row.get("type") == "contains" for row in lean)
        diagnostics = self._store.rebuild_from_output_records(
            records=records,
            manifest_hash=snapshot.manifest_hash,
        )
        self._write_manifest(snapshot)
        summary = {
            "repo_root": str(self._repo_root),
            "index_path": str(self._index_path),
            "file_count": snapshot.file_count,
            "skipped_count": len(snapshot.skipped),
            "python_module_count": len(symbol_index.modules_by_file),
            "lean_module_count": len(lean_sources),
            "lean_symbol_count": lean_count,
            "lean_reference_count": sum(row.get("type") == "references" for row in lean),
            "symbol_count": lean_count + sum(
                len(analysis.symbols) for analysis in symbol_index.modules_by_file.values()
            ),
            "call_edge_count": sum(len(edges) for edges in symbol_index.call_edges_by_file.values()),
            "unresolved_call_sites": symbol_index.unresolved_call_sites,
            "parse_errors": list(symbol_index.parse_errors),
            "record_count": len(records),
        }
        return SliceIndexResult(
            manifest_hash=snapshot.manifest_hash,
            diagnostics=dict(diagnostics),
            summary=summary,
        )

    def _read_sources(self, snapshot: RepositorySnapshot, language: str) -> dict[str, str]:
        sources: dict[str, str] = {}
        for snapshot_file in snapshot.files:
            if snapshot_file.language != language:
                continue
            target = self._repo_root / snapshot_file.path
            try:
                sources[snapshot_file.path] = target.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
        return sources

    def _write_manifest(self, snapshot: RepositorySnapshot) -> None:
        self._manifest_path.parent.mkdir(parents=True, exist_ok=True)
        payload = manifest_payload(snapshot)
        temp_path = self._manifest_path.with_name(f".{self._manifest_path.name}.tmp")
        temp_path.write_text(
            json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
            encoding="utf-8",
        )
        temp_path.replace(self._manifest_path)
