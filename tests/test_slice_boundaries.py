"""Boundary-gate tests for the CodeCompass repository (LOK-44, LOK-42 Rec. 7)."""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

from tests.support import REPO_ROOT


def _load_gate_module():
    script_path = REPO_ROOT / "scripts" / "check_slice_boundaries.py"
    spec = importlib.util.spec_from_file_location("check_slice_boundaries", script_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # Frozen slots dataclasses inside the gate need their module registered
    # in sys.modules while the module body executes.
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(spec.name, None)
    return module


class BoundaryScannerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.gate = _load_gate_module()

    def test_forbidden_hub_worker_framework_imports_are_flagged(self) -> None:
        source = (
            "from agent.services.planning_service import PlanningService\n"
            "import worker.retrieval.codecompass_retriever\n"
            "import flask\n"
        )
        violations = self.gate.scan_source(path="sample.py", source=source)
        self.assertEqual(len(violations), 3)

    def test_optional_imports_inside_try_are_allowed(self) -> None:
        source = (
            "try:\n"
            "    from worker.retrieval.codecompass_graph_visual_metrics import materialize\n"
            "except ImportError:\n"
            "    materialize = None\n"
        )
        self.assertEqual(self.gate.scan_source(path="sample.py", source=source), [])

    def test_clean_source_has_no_violations(self) -> None:
        source = "from ananta_codecompass.graph_store import CodeCompassGraphStore\nimport json\n"
        self.assertEqual(self.gate.scan_source(path="sample.py", source=source), [])

    def test_syntax_errors_are_reported_as_violations(self) -> None:
        violations = self.gate.scan_source(path="broken.py", source="def oops(:\n")
        self.assertEqual(len(violations), 1)
        self.assertIn("syntax_error", violations[0])


class BoundaryBaselineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.gate = _load_gate_module()

    def _write_repo(self, tmp: Path, *, kernel_source: str) -> Path:
        repo_root = tmp / "repo"
        package = repo_root / "ananta_codecompass"
        package.mkdir(parents=True)
        (package / "host_bridge.py").write_text(kernel_source, encoding="utf-8")
        reports = repo_root / "reports"
        reports.mkdir()
        return repo_root

    def _write_baseline(self, repo_root: Path, text: str) -> None:
        (repo_root / "reports" / "slice-boundary-baseline.txt").write_text(text, encoding="utf-8")

    def test_documented_layer_entry_suppresses_the_violation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = self._write_repo(Path(tmp), kernel_source="import worker.retrieval.legacy\n")
            self._write_baseline(
                repo_root,
                "layer: ananta_codecompass/host_bridge.py worker -- documented host bridge\n",
            )
            violations = self.gate.check_boundaries(repo_root)
            self.assertEqual(violations, [])

    def test_stale_layer_entry_fails_the_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = self._write_repo(Path(tmp), kernel_source="import json\n")
            self._write_baseline(
                repo_root,
                "layer: ananta_codecompass/host_bridge.py worker -- no longer violated\n",
            )
            violations = self.gate.check_boundaries(repo_root)
            self.assertEqual(len(violations), 1)
            self.assertIn("stale layer entry", violations[0])

    def test_undocumented_violation_still_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = self._write_repo(Path(tmp), kernel_source="import flask\n")
            violations = self.gate.check_boundaries(repo_root)
            self.assertEqual(len(violations), 1)
            self.assertIn("forbidden import root 'flask'", violations[0])

    def test_malformed_baseline_entry_is_a_finding(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = self._write_repo(Path(tmp), kernel_source="import json\n")
            self._write_baseline(repo_root, "layer: ananta_codecompass/host_bridge.py -- root token missing\n")
            violations = self.gate.check_boundaries(repo_root)
            self.assertEqual(len(violations), 1)
            self.assertIn("malformed baseline entry", violations[0])

    def test_baseline_entry_without_justification_is_a_finding(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = self._write_repo(Path(tmp), kernel_source="import json\n")
            self._write_baseline(repo_root, "layer: ananta_codecompass/host_bridge.py worker\n")
            violations = self.gate.check_boundaries(repo_root)
            self.assertEqual(len(violations), 1)
            self.assertIn("needs a justification", violations[0])

    def test_stale_parity_exemption_fails_the_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo_root = root / "repo"
            ananta_root = root / "ananta"
            for base in (repo_root, ananta_root):
                package = base / "ananta_codecompass"
                package.mkdir(parents=True)
                (package / "graph_store.py").write_text("VALUE = 1\n", encoding="utf-8")
            (repo_root / "reports").mkdir()
            self._write_baseline(
                repo_root,
                "parity: ananta_codecompass/graph_store.py -- identical again\n",
            )
            baseline = self.gate.load_baseline(repo_root)
            violations = self.gate.check_kernel_parity(repo_root, ananta_root, baseline=baseline)
            self.assertEqual(len(violations), 1)
            self.assertIn("stale exemption", violations[0])


class RepositoryBoundaryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.gate = _load_gate_module()

    def test_repository_passes_layer_separation_rule(self) -> None:
        violations = self.gate.check_boundaries(REPO_ROOT)
        self.assertEqual(violations, [])

    def test_kernel_parity_when_ananta_tree_is_discoverable(self) -> None:
        ananta_root = self.gate.discover_ananta_root(REPO_ROOT)
        if ananta_root is None:
            self.skipTest("no Ananta tree discoverable on this host")
        violations = self.gate.check_kernel_parity(REPO_ROOT, ananta_root)
        self.assertEqual(violations, [])


if __name__ == "__main__":
    unittest.main()

