"""Indexer pipeline tests: snapshot -> records -> kernel graph store."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tests.support import (
    FIXTURE_CALL_EDGE_COUNT,
    FIXTURE_FILE_COUNT,
    FIXTURE_PYTHON_MODULE_COUNT,
    FIXTURE_RECORD_COUNT,
    FIXTURE_REPO,
    FIXTURE_SYMBOL_COUNT,
    FIXTURE_UNRESOLVED_CALL_SITES,
    SliceTestCase,
)

from ananta_codecompass.graph_store import CodeCompassGraphStore
from codecompass_slice.indexer import SLICE_INDEX_SUMMARY_SCHEMA, RepositoryIndexer
from codecompass_slice.manifest import SLICE_MANIFEST_SCHEMA


class IndexerSummaryTest(SliceTestCase):
    def test_summary_is_regression_anchored(self) -> None:
        summary = self.index_result.summary
        self.assertEqual(summary["file_count"], FIXTURE_FILE_COUNT)
        self.assertEqual(summary["python_module_count"], FIXTURE_PYTHON_MODULE_COUNT)
        self.assertEqual(summary["symbol_count"], FIXTURE_SYMBOL_COUNT)
        self.assertEqual(summary["call_edge_count"], FIXTURE_CALL_EDGE_COUNT)
        self.assertEqual(summary["unresolved_call_sites"], FIXTURE_UNRESOLVED_CALL_SITES)
        self.assertEqual(summary["record_count"], FIXTURE_RECORD_COUNT)
        self.assertEqual(summary["parse_errors"], [])

    def test_diagnostics_report_ready_status(self) -> None:
        self.assertEqual(self.index_result.diagnostics["status"], "ready")
        self.assertGreater(self.index_result.diagnostics["node_count"], 0)

    def test_payload_envelope_schema(self) -> None:
        payload = self.index_result.as_payload()
        self.assertEqual(payload["schema"], SLICE_INDEX_SUMMARY_SCHEMA)
        self.assertEqual(payload["manifest_hash"], self.index_result.manifest_hash)
        self.assertEqual(len(payload["manifest_hash"]), 64)


class IndexerArtifactTest(SliceTestCase):
    def test_manifest_artifact_is_written_and_scoped(self) -> None:
        self.assertTrue(self.manifest_path.is_file())
        payload = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(payload["schema"], SLICE_MANIFEST_SCHEMA)
        self.assertEqual(payload["manifest_hash"], self.index_result.manifest_hash)
        self.assertEqual(payload["file_count"], FIXTURE_FILE_COUNT)

    def test_index_artifact_loads_through_kernel_store(self) -> None:
        store = CodeCompassGraphStore(index_path=self.index_path)
        payload = store.load()
        self.assertEqual(payload["state"]["manifest_hash"], self.index_result.manifest_hash)
        node_index = payload["node_index"]
        self.assertEqual(len(node_index["by_kind"].get("file", [])), FIXTURE_FILE_COUNT)
        self.assertIn("Calculator", node_index["by_name"])
        self.assertIn("validate_positive", node_index["by_name"])
        self.assertIsNotNone(store.get_node(node_id="py:samplecalc/core.py::Calculator"))
        semantic = store.find_semantic_nodes(symbol="Calculator", limit=5)
        self.assertEqual([row["id"] for row in semantic], ["py:samplecalc/core.py::Calculator"])

    def test_reindexing_is_byte_deterministic(self) -> None:
        first_bytes = self.index_path.read_bytes()
        comparable = lambda summary: {key: value for key, value in summary.items() if key != "index_path"}  # noqa: E731
        with tempfile.TemporaryDirectory() as tmp:
            second_index = Path(tmp) / "again.json"
            second = RepositoryIndexer(repo_root=FIXTURE_REPO, index_path=second_index).index()
            self.assertEqual(second.manifest_hash, self.index_result.manifest_hash)
            self.assertEqual(comparable(second.summary), comparable(self.index_result.summary))
            self.assertEqual(second_index.read_bytes(), first_bytes)

    def test_missing_repo_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            indexer = RepositoryIndexer(
                repo_root=Path(tmp) / "absent",
                index_path=Path(tmp) / "index.json",
            )
            with self.assertRaises(ValueError) as ctx:
                indexer.index()
        self.assertIn("codecompass_slice_repo_not_found", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
