"""Python symbol extraction and call-resolution tests."""

from __future__ import annotations

import unittest

from tests.support import (
    FIXTURE_CALL_EDGE_COUNT,
    FIXTURE_PYTHON_MODULE_COUNT,
    FIXTURE_REPO,
    FIXTURE_SYMBOL_COUNT,
    FIXTURE_SYMBOL_IDS,
    FIXTURE_UNRESOLVED_CALL_SITES,
)

from codecompass_slice.manifest import scan_repository
from codecompass_slice.python_symbols import (
    build_python_symbol_index,
    module_name_for_path,
    symbol_id_for,
)


def _fixture_sources() -> dict[str, str]:
    sources: dict[str, str] = {}
    for snapshot_file in scan_repository(FIXTURE_REPO).files:
        if snapshot_file.language != "python":
            continue
        sources[snapshot_file.path] = (FIXTURE_REPO / snapshot_file.path).read_text(encoding="utf-8")
    return sources


class SymbolExtractionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.index = build_python_symbol_index(_fixture_sources())

    def test_module_and_symbol_counts_are_regression_anchored(self) -> None:
        self.assertEqual(len(self.index.modules_by_file), FIXTURE_PYTHON_MODULE_COUNT)
        total = sum(len(analysis.symbols) for analysis in self.index.modules_by_file.values())
        self.assertEqual(total, FIXTURE_SYMBOL_COUNT)
        self.assertEqual(self.index.parse_errors, ())

    def test_fixture_symbol_identities(self) -> None:
        collected = {
            symbol.symbol_id
            for analysis in self.index.modules_by_file.values()
            for symbol in analysis.symbols
        }
        self.assertEqual(collected, FIXTURE_SYMBOL_IDS)

    def test_module_naming_includes_init_packages(self) -> None:
        self.assertEqual(module_name_for_path("samplecalc/__init__.py"), "samplecalc")
        self.assertEqual(module_name_for_path("app/service.py"), "app.service")
        self.assertEqual(symbol_id_for("app/service.py", "OrderService"), "py:app/service.py::OrderService")

    def test_symbol_kinds_and_line_ranges(self) -> None:
        analysis = self.index.modules_by_file["samplecalc/core.py"]
        by_qualified = {symbol.qualified_name: symbol for symbol in analysis.symbols}
        self.assertEqual(by_qualified["Calculator"].kind, "class")
        self.assertEqual(by_qualified["Calculator.add"].kind, "method")
        self.assertEqual(by_qualified["validate_positive"].kind, "function")
        self.assertLess(by_qualified["Calculator"].line_start, by_qualified["Calculator.add"].line_start)
        self.assertGreaterEqual(by_qualified["Calculator.add"].line_end, by_qualified["Calculator.add"].line_start)
        self.assertIn("def add", by_qualified["Calculator.add"].signature)
        self.assertEqual(by_qualified["Calculator.add"].summary, "Return the sum of two validated numbers.")


class CallResolutionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.index = build_python_symbol_index(_fixture_sources())

    def _edges(self) -> set[tuple[str, str, str]]:
        edges: set[tuple[str, str, str]] = set()
        for file_edges in self.index.call_edges_by_file.values():
            for edge in file_edges:
                edges.add((edge.source_symbol_id, edge.target_symbol_id, edge.resolved_via))
        return edges

    def test_fixture_call_edge_ground_truth(self) -> None:
        total = sum(len(edges) for edges in self.index.call_edges_by_file.values())
        self.assertEqual(total, FIXTURE_CALL_EDGE_COUNT)
        self.assertEqual(self.index.unresolved_call_sites, FIXTURE_UNRESOLVED_CALL_SITES)
        edges = self._edges()
        self.assertIn(
            ("py:app/util.py::normalize", "py:app/util.py::slugify", "local"),
            edges,
        )
        self.assertIn(
            ("py:app/service.py::OrderService.place_order", "py:app/util.py::slugify", "global_unique"),
            edges,
        )
        self.assertIn(
            ("py:samplecalc/core.py::Calculator.add", "py:samplecalc/core.py::validate_positive", "local"),
            edges,
        )

    def test_ambiguous_global_names_do_not_resolve(self) -> None:
        sources = {
            "left.py": "def shared():\n    return 1\n",
            "right.py": "def shared():\n    return 2\n",
            "caller.py": "def run():\n    return shared()\n",
        }
        index = build_python_symbol_index(sources)
        edges = index.call_edges_by_file["caller.py"]
        self.assertEqual(edges, ())
        self.assertEqual(index.unresolved_call_sites, 1)

    def test_syntax_errors_are_bounded_diagnostics(self) -> None:
        sources = {"broken.py": "def oops(:\n    pass\n", "fine.py": "VALUE = 1\n"}
        index = build_python_symbol_index(sources)
        self.assertEqual(len(index.parse_errors), 1)
        self.assertIn("broken.py", index.parse_errors[0])
        self.assertIn("syntax_error", index.parse_errors[0])
        self.assertEqual(index.modules_by_file["broken.py"].symbols, ())


if __name__ == "__main__":
    unittest.main()
