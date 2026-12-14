"""Contract tests for the vendored ``ananta_contracts`` subset.

The subset ships only the contract modules the CodeCompass graph core
imports. These tests pin the published constants and identity behaviour as
regression snapshots; byte parity against a discoverable Ananta tree is
enforced separately by ``scripts/check_slice_boundaries.py``.
"""

from __future__ import annotations

import hashlib
import unittest

from ananta_contracts.codecompass_graph_limits import (
    MAX_CODECOMPASS_GRAPH_ARTIFACT_BYTES,
    MAX_CODECOMPASS_SEMANTIC_BYTES_PER_PARTITION,
    MAX_CODECOMPASS_SEMANTIC_PARTITIONS,
    MAX_CODECOMPASS_SEMANTIC_RECORDS_PER_PARTITION,
    MAX_CODECOMPASS_SEMANTIC_TOTAL_OUTPUT_BYTES,
)
from ananta_contracts.codecompass_semantic_partitions import (
    CODECOMPASS_REPOSITORY_ROOT_DOMAIN,
    codecompass_semantic_domain_key,
    codecompass_semantic_repository_root_domain_key,
)


class GraphLimitsSnapshotTest(unittest.TestCase):
    def test_published_limits_are_regression_anchored(self) -> None:
        self.assertEqual(MAX_CODECOMPASS_GRAPH_ARTIFACT_BYTES, 32 * 1024 * 1024)
        self.assertEqual(MAX_CODECOMPASS_SEMANTIC_PARTITIONS, 256)
        self.assertEqual(MAX_CODECOMPASS_SEMANTIC_RECORDS_PER_PARTITION, 5_000)
        self.assertEqual(MAX_CODECOMPASS_SEMANTIC_BYTES_PER_PARTITION, 4 * 1024 * 1024)
        self.assertEqual(MAX_CODECOMPASS_SEMANTIC_TOTAL_OUTPUT_BYTES, 8 * 1024 * 1024)


class SemanticPartitionIdentityTest(unittest.TestCase):
    def test_domain_key_is_sha256_of_the_exact_domain(self) -> None:
        expected = "sha256:" + hashlib.sha256(b"app").hexdigest()
        self.assertEqual(codecompass_semantic_domain_key("app"), expected)
        self.assertEqual(codecompass_semantic_domain_key("app"), codecompass_semantic_domain_key("app"))

    def test_repository_root_identity_is_namespace_separated(self) -> None:
        root_key = codecompass_semantic_repository_root_domain_key()
        literal_key = codecompass_semantic_domain_key(CODECOMPASS_REPOSITORY_ROOT_DOMAIN)
        self.assertNotEqual(root_key, literal_key)
        self.assertTrue(root_key.startswith("sha256:"))


if __name__ == "__main__":
    unittest.main()
