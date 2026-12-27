"""Warm and forced-full runs must produce identical graph and manifest bytes."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from codecompass_slice.indexer import RepositoryIndexer


class IncrementalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.index = self.root / "graph.json"
        self.worker = RepositoryIndexer(repo_root=self.root, index_path=self.index)
        self.cache = self.worker.cache_path
        self.write("left.py", "def shared(): pass\n")
        self.write("caller.py", "def main(): shared()\n")
        self.write("A.lean", "lemma sourceLemma : True := trivial\n")
        self.write("B.lean", "import A\nlemma target : True := sourceLemma\n")
        self.write("readme.txt", "documentation")

    def write(self, name, source):
        (self.root / name).write_text(source, encoding="utf-8")

    def assert_full_parity(self, actual):
        before = (self.index.read_bytes(), self.worker.manifest_path.read_bytes())
        forced = self.worker.index(incremental=False)
        self.assertEqual(forced.summary["incremental"]["cache_status"], "full")
        self.assertEqual(forced.summary["incremental"]["reused"], 0)
        self.assertEqual(forced.manifest_hash, actual.manifest_hash)
        self.assertEqual(before, (self.index.read_bytes(), self.worker.manifest_path.read_bytes()))
        for key in actual.summary.keys() - {"incremental"}:
            self.assertEqual(actual.summary[key], forced.summary[key], key)

    def test_hot_run_skips_parsers(self):
        self.write("broken.py", "def broken(:\n")
        first = self.worker.index()
        self.assertEqual(first.summary["incremental"]["parsed"], 5)
        self.assertEqual(first.summary["incremental"]["cache_status"], "cold")
        self.assertEqual(first.summary["file_count"], 6)
        cache_bytes = self.cache.read_bytes()
        with patch("codecompass_slice.indexer._parse", side_effect=AssertionError("unexpected parser")):
            hot = self.worker.index()
        self.assertEqual(hot.summary["incremental"]["reused"], 5)
        self.assertEqual(hot.summary["parse_errors"], first.summary["parse_errors"])
        analysis = json.loads(self.worker.manifest_path.read_text())["analysis"]
        expected = {key: hot.summary[key] for key in ("parse_errors", "polyglot", "unresolved_call_sites")}
        self.assertEqual(analysis, expected)
        self.assertEqual(hot.manifest_hash, first.manifest_hash)
        self.assertEqual(cache_bytes, self.cache.read_bytes())
        self.assert_full_parity(hot)

    def test_edit_rename_and_delete_relink_every_module(self):
        first = self.worker.index()
        self.assertEqual(first.summary["lean_reference_count"], 1)
        self.assertEqual(first.summary["call_edge_count"], 1)
        self.write("right.py", "def shared(): pass\n")
        self.write("A.lean", "lemma editedLemma : True := trivial\n")
        edited = self.worker.index()
        self.assertEqual(edited.summary["incremental"]["parsed"], 2)
        self.assertEqual(edited.summary["incremental"]["reused"], 3)
        self.assertEqual(edited.summary["lean_reference_count"], 0)
        self.assertEqual(edited.summary["call_edge_count"], 0)
        self.assert_full_parity(edited)
        (self.root / "left.py").rename(self.root / "moved.py")
        (self.root / "right.py").unlink()
        moved = self.worker.index()
        self.assertEqual(moved.summary["incremental"]["parsed"], 1)
        self.assertEqual(moved.summary["incremental"]["removed"], 2)
        self.assertEqual(moved.summary["call_edge_count"], 1)
        self.assertNotIn("left.py", self.index.read_text())
        self.assertIn("py:moved.py::shared", self.index.read_text())
        self.assert_full_parity(moved)

    def test_lean_new_ambiguous_import(self):
        self.worker.index()
        (self.root / "other").mkdir()
        self.write("other/A.lean", "def otherValue := 1")
        result = self.worker.index()
        self.assertEqual(result.summary["incremental"]["parsed"], 1)
        self.assertEqual(result.summary["lean_reference_count"], 0)
        self.assert_full_parity(result)

    def test_partial_corruption_and_version_invalidation(self):
        self.worker.index()
        payload = json.loads(self.cache.read_text())
        payload["files"]["left.py"]["data"]["module"]["symbols"][0]["name"] = "corrupted"
        self.cache.write_text(json.dumps(payload))
        repaired = self.worker.index()
        self.assertEqual(repaired.summary["incremental"]["invalid"], 1)
        self.assertEqual(repaired.summary["incremental"]["parsed"], 1)
        self.assertEqual(repaired.summary["incremental"]["reused"], 3)
        self.assert_full_parity(repaired)
        payload["parser_version"] = "old"
        self.cache.write_text(json.dumps(payload))
        updated = self.worker.index()
        self.assertEqual(updated.summary["incremental"]["cache_status"], "version_changed")
        self.assertEqual(updated.summary["incremental"]["parsed"], 4)
        self.assert_full_parity(updated)
        self.cache.write_bytes(b'{"truncated":')
        recovered = self.worker.index()
        self.assertEqual(recovered.summary["incremental"]["cache_status"], "invalid")
        self.assert_full_parity(recovered)

    def test_no_cache_commit_on_failed_index(self):
        self.worker.index()
        original = self.cache.read_bytes()
        self.write("left.py", "def changed(): pass")
        with patch.object(self.worker._store, "rebuild_from_output_records", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.worker.index()
        self.assertEqual(original, self.cache.read_bytes())
        self.assertEqual(self.worker.index().summary["incremental"]["parsed"], 1)

    def test_warm_snapshot_integrity(self):
        self.worker.index()
        with patch("codecompass_slice.indexer.read_repository_file", return_value=(b"changed", "")):
            with self.assertRaisesRegex(ValueError, "snapshot_changed"):
                self.worker.index()

    def test_cache_size_limit(self):
        with patch("codecompass_slice.incremental.MAX_CACHE_BYTES", 32):
            result = self.worker.index()
        self.assertEqual(result.summary["incremental"]["cache_status"], "oversized")
        self.assertFalse(self.cache.exists())
        self.assert_full_parity(result)

    def test_mixed_language_cold_warm_full_parity(self):
        self.write("app.js", "export function main() { return 1; }")
        self.write("lib.ts", "export function run():number { return 2; }")
        cold = self.worker.index()
        self.assertEqual(cold.summary["incremental"]["parsed"], 6)
        payload = (self.worker.manifest_path.read_bytes(), self.index.read_bytes())
        warm = self.worker.index()
        self.assertEqual(warm.summary["incremental"]["reused"], 6)
        self.assertEqual(payload, (self.worker.manifest_path.read_bytes(), self.index.read_bytes()))
        self.assert_full_parity(warm)

    def test_polyglot_adapter_cache(self):
        self.write("app.js", "export function demo() {}")

        def parse(path, language, source):
            return dict(path=path, language=language, lines=source.count("\n"))

        def link(analyses, *, python_index, lean_records):
            self.assertEqual(set(analyses), {"left.py", "caller.py", "app.js"})
            self.assertTrue(python_index.modules_by_file)
            self.assertTrue(lean_records)
            return [], {"call_edge_count": 2, "symbol_count": 4}

        with patch("codecompass_slice.indexer.parse_file", side_effect=parse) as parse_spy, \
                patch("codecompass_slice.indexer.link", side_effect=link) as link_spy:
            self.worker.index()
            hot = self.worker.index()
            self.assertEqual(parse_spy.call_count, 3)
            self.assertEqual(link_spy.call_count, 2)
            self.assertEqual(hot.summary["call_edge_count"], 3)
            self.assertEqual(hot.summary["symbol_count"], 8)
            self.assertEqual(hot.summary["incremental"]["reused"], 5)
            self.assert_full_parity(hot)
