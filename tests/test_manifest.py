"""Manifest/snapshot contract tests for the CodeCompass slice."""

from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

from tests.support import FIXTURE_FILE_COUNT, FIXTURE_REPO, REPO_ROOT

from codecompass_slice.manifest import (
    SLICE_MANIFEST_SCHEMA,
    compute_manifest_hash,
    language_for_path,
    manifest_payload,
    scan_repository,
)


class ScanRepositoryTest(unittest.TestCase):
    def test_fixture_snapshot_is_deterministic_and_complete(self) -> None:
        first = scan_repository(FIXTURE_REPO)
        second = scan_repository(FIXTURE_REPO)
        self.assertEqual(first.manifest_hash, second.manifest_hash)
        self.assertEqual(first.file_count, FIXTURE_FILE_COUNT)
        paths = [item.path for item in first.files]
        self.assertEqual(paths, sorted(paths))
        self.assertIn("README.md", paths)
        self.assertIn("samplecalc/core.py", paths)

    def test_languages_are_declared_per_path(self) -> None:
        snapshot = scan_repository(FIXTURE_REPO)
        languages = {item.path: item.language for item in snapshot.files}
        self.assertEqual(languages["README.md"], "markdown")
        self.assertEqual(languages["samplecalc/core.py"], "python")
        self.assertEqual(language_for_path("unknown/file.xyz"), "text")

    def test_file_hashes_match_content(self) -> None:
        snapshot = scan_repository(FIXTURE_REPO)
        target = FIXTURE_REPO / "samplecalc" / "core.py"
        expected = hashlib.sha256(target.read_bytes()).hexdigest()
        by_path = {item.path: item for item in snapshot.files}
        self.assertEqual(by_path["samplecalc/core.py"].sha256, expected)

    def test_manifest_hash_is_order_independent(self) -> None:
        snapshot = scan_repository(FIXTURE_REPO)
        shuffled = tuple(reversed(list(snapshot.files)))
        self.assertEqual(compute_manifest_hash(list(shuffled)), snapshot.manifest_hash)


class ScanRepositorySkipRulesTest(unittest.TestCase):
    def test_binary_and_tooling_files_are_skipped_with_reasons(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "keep.py").write_text("VALUE = 1\n", encoding="utf-8")
            (root / "blob.bin").write_bytes(b"\x00\x01")
            (root / "image.png").write_bytes(b"\x89PNG")
            (root / "undecodable.py").write_bytes(b"\xff\xfe\x00bad")
            pycache = root / "__pycache__"
            pycache.mkdir()
            (pycache / "stale.pyc").write_bytes(b"\x00")
            (root / "docs").mkdir()
            (root / "docs" / "note.md").write_text("# note\n", encoding="utf-8")

            snapshot = scan_repository(root)

            admitted = {item.path for item in snapshot.files}
            self.assertEqual(admitted, {"keep.py", "docs/note.md"})
            reasons = {item.path: item.reason for item in snapshot.skipped}
            self.assertEqual(reasons["blob.bin"], "skipped_suffix")
            self.assertEqual(reasons["image.png"], "skipped_suffix")
            self.assertEqual(reasons["undecodable.py"], "binary_or_undecodable")
            self.assertNotIn("__pycache__/stale.pyc", reasons)

    def test_missing_repo_raises_bounded_error(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            scan_repository(REPO_ROOT / "does-not-exist")
        self.assertIn("codecompass_slice_repo_not_found", str(ctx.exception))


class ManifestPayloadTest(unittest.TestCase):
    def test_payload_round_trips_schema_and_identity(self) -> None:
        snapshot = scan_repository(FIXTURE_REPO)
        payload = manifest_payload(snapshot)
        self.assertEqual(payload["schema"], SLICE_MANIFEST_SCHEMA)
        self.assertEqual(payload["manifest_hash"], snapshot.manifest_hash)
        self.assertEqual(payload["file_count"], FIXTURE_FILE_COUNT)
        self.assertEqual(len(payload["files"]), FIXTURE_FILE_COUNT)


if __name__ == "__main__":
    unittest.main()
