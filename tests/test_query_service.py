"""Query-service tests: ranked evidence, node lookup and bounded neighborhoods."""

from __future__ import annotations

import json

from tests.support import FIXTURE_REPO, SliceTestCase

from codecompass_slice.query_service import (
    NODE_RESULT_SCHEMA,
    QUERY_RESULT_SCHEMA,
    SliceQueryService,
)

CALCULATOR_NODE_ID = "py:samplecalc/core.py::Calculator"
VALIDATE_NODE_ID = "py:samplecalc/core.py::validate_positive"


class QueryServiceTest(SliceTestCase):
    def setUp(self) -> None:
        self.service = SliceQueryService(repo_root=FIXTURE_REPO, index_path=self.index_path)

    def test_symbol_question_ranks_core_module_with_snippets(self) -> None:
        envelope = self.service.query("Calculator add multiply")
        self.assertEqual(envelope["schema"], QUERY_RESULT_SCHEMA)
        self.assertEqual(envelope["manifest_hash"], self.index_result.manifest_hash)
        self.assertTrue(envelope["results"])
        top = envelope["results"][0]
        self.assertEqual(top["path"], "samplecalc/core.py")
        self.assertIn("Calculator", top["symbols"])
        snippet_text = "\n".join(snippet["text"] for snippet in top["snippets"])
        self.assertTrue("class Calculator" in snippet_text or "def add" in snippet_text)
        for snippet in top["snippets"]:
            self.assertLessEqual(len(snippet["text"]), 4_000)

    def test_query_is_deterministic(self) -> None:
        first = self.service.query("validate_positive usage")
        second = self.service.query("validate_positive usage")
        self.assertEqual(json.dumps(first, sort_keys=True), json.dumps(second, sort_keys=True))

    def test_relations_expose_heuristic_call_evidence(self) -> None:
        envelope = self.service.query("validate_positive")
        core_result = next(item for item in envelope["results"] if item["path"] == "samplecalc/core.py")
        call_relations = [
            relation
            for relation in core_result["relations"]
            if relation["edge_type"] == "calls_probable_target"
        ]
        self.assertTrue(call_relations)
        self.assertTrue(all(relation["heuristic"] for relation in call_relations))

    def test_empty_question_is_bounded(self) -> None:
        envelope = self.service.query("   ")
        self.assertEqual(envelope["results"], [])
        self.assertEqual(envelope["warnings"], ["empty_query"])

    def test_limit_is_clamped(self) -> None:
        envelope = self.service.query("Calculator", limit=0)
        self.assertEqual(envelope["diagnostics"]["limit"], 1)
        envelope = self.service.query("Calculator", limit=10_000)
        self.assertEqual(envelope["diagnostics"]["limit"], 50)


class NodeLookupTest(SliceTestCase):
    def setUp(self) -> None:
        self.service = SliceQueryService(repo_root=FIXTURE_REPO, index_path=self.index_path)

    def test_known_node_returns_incident_edges(self) -> None:
        result = self.service.node(CALCULATOR_NODE_ID)
        self.assertEqual(result["schema"], NODE_RESULT_SCHEMA)
        self.assertTrue(result["found"])
        outgoing_types = {edge["edge_type"] for edge in result["outgoing"]}
        self.assertIn("child_of_type", outgoing_types)
        self.assertGreaterEqual(len(result["outgoing"]), 3)

    def test_unknown_node_fails_closed(self) -> None:
        result = self.service.node("py:nowhere.py::Ghost")
        self.assertFalse(result["found"])
        self.assertIsNone(result["node"])


class NeighborhoodTest(SliceTestCase):
    def setUp(self) -> None:
        self.service = SliceQueryService(repo_root=FIXTURE_REPO, index_path=self.index_path)

    def test_outgoing_neighborhood_covers_methods_and_calls(self) -> None:
        result = self.service.neighborhood(CALCULATOR_NODE_ID, direction="outgoing", depth=2)
        node_ids = {node["id"] for node in result["nodes"]}
        self.assertIn(CALCULATOR_NODE_ID, node_ids)
        self.assertIn("py:samplecalc/core.py::Calculator.add", node_ids)
        self.assertIn("py:samplecalc/core.py::validate_positive", node_ids)

    def test_incoming_neighborhood_reaches_callers(self) -> None:
        result = self.service.neighborhood(VALIDATE_NODE_ID, direction="incoming", depth=1)
        node_ids = {node["id"] for node in result["nodes"]}
        self.assertIn("py:samplecalc/core.py::Calculator.add", node_ids)
        self.assertIn("py:samplecalc/service.py::ReportService.summarize", node_ids)

    def test_invalid_direction_and_missing_seed_are_bounded(self) -> None:
        with self.assertRaises(ValueError):
            self.service.neighborhood(CALCULATOR_NODE_ID, direction="sideways")
        result = self.service.neighborhood("py:nowhere.py::Ghost")
        self.assertEqual(result["warnings"], ["node_not_found"])
        self.assertEqual(result["nodes"], [])

    def test_node_bound_truncates(self) -> None:
        result = self.service.neighborhood(CALCULATOR_NODE_ID, direction="both", depth=3, max_nodes=2)
        self.assertTrue(result["truncated"])
        self.assertLessEqual(len(result["nodes"]), 2)


if __name__ == "__main__":
    unittest.main()
