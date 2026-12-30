"""Water snapshot, full-grid comparisons and fail-closed native evidence."""

import json
import os
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from codecompass_slice.blood_python import translate
from codecompass_slice.blood_symbols import BloodError
from codecompass_slice.query_service import SliceQueryService
from scripts.blood_water_native import NAMES, PINS, ROOT, observations, sha
from scripts.verify_blood_water import GRID, compare, python_rows, verify

FIXTURE = ROOT / "examples/blood-water"
GRAMMAR = find_spec("codecompass_blood_grammar") and find_spec("tree_sitter")


class WaterTests(unittest.TestCase):
    def test_partial_or_cached_native_reports_are_rejected(self) -> None:
        report = {
            "ok": True,
            "requested_engine": "native",
            "executed": 16,
            "passed": 16,
            "cached": 0,
            "choices": [],
            "refusals": [],
        }
        for x in range(16):
            lines = "".join(f"water_tests.blood:{3 + x * 34 + i}: {i}\n" for i in range(32))
            report["choices"].append(
                {
                    "name": f"water.row_{x}",
                    "engine": "native",
                    "cached": False,
                    "observation": {"engine": "native", "stop": "Complete", "ran": 1, "stderr": lines},
                }
            )
        self.assertEqual(observations(report)[255], [30, 31])
        row = report["choices"][2]
        for field, value in [("cached", True), ("name", "water.row_1"), ("engine", "vm")]:
            with self.subTest(field=field), patch.dict(row, {field: value}), self.assertRaises(BloodError):
                observations(report)
        row["observation"]["stderr"] = row["observation"]["stderr"].split("\n", 1)[1]
        with self.assertRaises(BloodError):
            observations(report)

    @unittest.skipUnless(GRAMMAR, "requires pinned Blood grammar")
    def test_all_pairs_mutant_and_rejection_of_wrong_native_values(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            sources = Path(folder)
            for name in NAMES:
                data = (FIXTURE / f"{name}.blood").read_bytes()
                (sources / f"{name}.blood").write_bytes(data)
                (sources / f"{name}.py").write_bytes(translate(data.decode()).python.encode())
            samples = python_rows(sources)
            (sources / "surface.py").write_text("raise RuntimeError()")
            with patch("subprocess.run", side_effect=AssertionError), self.assertRaises(BloodError):
                python_rows(sources)
        expected = [[max(0, x - c), x - max(0, x - c)] for x, c in GRID]
        totals, _ = compare(samples, expected)
        self.assertEqual(
            totals,
            {
                "pairs": 256,
                "uncut": 136,
                "clipped": 120,
                "surface": 680,
                "underground": 1240,
                "mutation_caught": 120,
                "caught_by_contract": 15,
                "caught_by_oracle_only": 105,
            },
        )
        expected[240][0] += 1
        with self.assertRaises(BloodError):
            compare(samples, expected)

    @unittest.skipUnless(GRAMMAR, "requires pinned Blood grammar")
    def test_effects_and_tuples_do_not_enter_the_scalar_backend(self) -> None:
        source = (FIXTURE / "surface.blood").read_text()
        for change in ["-> (i64, i64)", "-> i64 needs { std.Fs }", "-> i64 fails { Broken }"]:
            with self.subTest(change=change), self.assertRaises(BloodError):
                translate(source.replace("-> i64", change))

    def test_incorrect_compiler_is_rejected_before_launch(self) -> None:
        with tempfile.TemporaryDirectory() as folder, patch("subprocess.run", side_effect=AssertionError):
            tools = Path(folder)
            (tools / "blood").write_bytes(b"unexpected")
            with self.assertRaises(BloodError):
                verify(tools, tools / "out")
            self.assertFalse((tools / "out/receipt.json").exists())

    @unittest.skipUnless(os.getenv("BLOOD_WATER_TOOLS"), "requires pinned Blood, std-store and Clang")
    def test_real_native_python_and_graph(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "bundle"
            verify(Path(os.environ["BLOOD_WATER_TOOLS"]), out)
            receipt = json.loads((out / "receipt.json").read_bytes())
            self.assertEqual(sha(out / "graph.json"), receipt["graph_sha256"])
            for name, pin in receipt["sha256"].items():
                self.assertEqual(sha(out / name), pin)
            self.assertEqual(json.loads((out / "sources.json").read_bytes()), PINS)
            graph = SliceQueryService(repo_root=out / "sources", index_path=out / "graph.json")
            node = graph.node("receipt:water")
            self.assertEqual(len(node["incoming"]), 4)
            self.assertEqual(node["node"]["source_record"]["attributes"]["totals"]["pairs"], 256)
            self.assertEqual(receipt["totals"]["mutation_caught"], 120)
            self.assertTrue(receipt["finite_parity"])
            self.assertFalse(receipt["equivalence_proved"])
            self.assertEqual(receipt["proof"], "none")
