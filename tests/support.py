"""Shared helpers for the CodeCompass slice test suite.

Every test module runs from the repository root (``scripts/run_tests.py`` or
``python3 -m unittest discover``). Helpers stay stdlib-only and deterministic:
the fixture repository is indexed into a fresh temporary directory per test
class, never into the source tree.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

FIXTURE_REPO = REPO_ROOT / "tests" / "fixtures" / "sample_repo"

# Exact, regression-anchored ground truth of the combined fixture tree
# (app/ order-domain sample + samplecalc/ calculator sample + scripts wrapper).
FIXTURE_FILE_COUNT = 11
FIXTURE_PYTHON_MODULE_COUNT = 10
FIXTURE_SYMBOL_COUNT = 18
FIXTURE_CALL_EDGE_COUNT = 13
FIXTURE_UNRESOLVED_CALL_SITES = 8
FIXTURE_RECORD_COUNT = 113

FIXTURE_SYMBOL_IDS = frozenset(
    {
        "py:app/main.py::main",
        "py:app/models.py::Order",
        "py:app/models.py::OrderLine",
        "py:app/service.py::OrderService",
        "py:app/service.py::OrderService.__init__",
        "py:app/service.py::OrderService.place_order",
        "py:app/util.py::normalize",
        "py:app/util.py::slugify",
        "py:samplecalc/cli.py::main",
        "py:samplecalc/core.py::Calculator",
        "py:samplecalc/core.py::Calculator.add",
        "py:samplecalc/core.py::Calculator.divide",
        "py:samplecalc/core.py::Calculator.multiply",
        "py:samplecalc/core.py::ValidationError",
        "py:samplecalc/core.py::validate_positive",
        "py:samplecalc/service.py::ReportService",
        "py:samplecalc/service.py::ReportService.__init__",
        "py:samplecalc/service.py::ReportService.summarize",
    }
)


class SliceTestCase(unittest.TestCase):
    """Base class providing a fresh indexed copy of the fixture repository."""

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp_dir = tempfile.TemporaryDirectory(prefix="codecompass-slice-test-")
        cls.index_path = Path(cls._tmp_dir.name) / "fixture_index.json"
        cls.manifest_path = Path(cls._tmp_dir.name) / "fixture_index.manifest.json"
        from codecompass_slice.indexer import RepositoryIndexer

        cls.index_result = RepositoryIndexer(
            repo_root=FIXTURE_REPO,
            index_path=cls.index_path,
            manifest_path=cls.manifest_path,
        ).index()

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp_dir.cleanup()
