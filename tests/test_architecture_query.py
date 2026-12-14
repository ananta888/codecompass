"""Architecture-query integration tests over the sliced fixture graph."""

from __future__ import annotations

from tests.support import FIXTURE_REPO, SliceTestCase

from ananta_codecompass.architecture_query import RESULT_SCHEMA, VALID_QUERY_TYPES
from codecompass_slice.query_service import SliceQueryService

CALCULATOR_NODE_ID = "py:samplecalc/core.py::Calculator"


class ArchitectureQueryTest(SliceTestCase):
    def setUp(self) -> None:
        self.service = SliceQueryService(repo_root=FIXTURE_REPO, index_path=self.index_path)

    def test_dto_impact_resolves_seed_and_returns_evidence_paths(self) -> None:
        result = self.service.architecture("dto-impact", "Calculator")
        self.assertEqual(result["schema"], RESULT_SCHEMA)
        self.assertEqual(result["query_type"], "dto-impact")
        resolved = result["seed"]["resolved_node_ids"]
        self.assertIn(CALCULATOR_NODE_ID, resolved)
        self.assertTrue(result["results"])
        for entry in result["results"]:
            self.assertTrue(entry["evidence_paths"])
        # Heuristic-only evidence must be flagged, never sold as hard truth.
        heuristic_flagged = any("heuristic" in warning for warning in result["warnings"]) or any(
            "heuristic" in entry_warning
            for entry in result["results"]
            for entry_warning in entry["warnings"]
        )
        self.assertTrue(heuristic_flagged)

    def test_invalid_query_type_lists_whitelist(self) -> None:
        result = self.service.architecture("drop-tables", "Calculator")
        self.assertEqual(result.get("error"), "invalid_query_type")
        self.assertEqual(result["valid_query_types"], VALID_QUERY_TYPES)

    def test_unresolved_seed_is_bounded(self) -> None:
        result = self.service.architecture("dto-impact", "DefinitelyNotASymbol")
        self.assertEqual(result["results"], [])
        self.assertIn("seed_not_resolved", result["warnings"])


if __name__ == "__main__":
    unittest.main()
