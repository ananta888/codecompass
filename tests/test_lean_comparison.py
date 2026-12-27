"""Small offline checks for the separately runnable corpus benchmark."""

import unittest
from copy import deepcopy

from scripts import lean_comparison as bench


class LeanComparisonTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(
            kind="main",
            q="Which result?",
            gold=["lean:M.lean:5::a", "lean:M.lean:9::b", "lean:N.lean:4::c"],
            lean=["lean:M.lean:5::a", "x", "y", "lean:N.lean:4::c"],
            texts=["a", "b", "c", "d"],
            files=["N.lean", "M.lean"],
            snips=[["M.lean", 1, 5], ["N.lean", 4, 8]],
        )

    def test_metrics_and_file_deduplication(self):
        self.assertEqual(
            bench.coverage(self.row),
            dict(first=False, hit5=True, files=1.0, seed_snip=True, snips=2 / 3, lean=2 / 3, lean3=1 / 3),
        )
        self.row["files"] = ["N.lean"]
        self.assertEqual(bench.coverage(self.row)["files"], 0.5)
        self.row["snips"] = [["N.lean", 5, 6]]
        self.assertEqual(bench.coverage(self.row)["snips"], 0)

    def test_unpaired_and_changed_text(self):
        prior = dict(k=5, manifest="m", suite_sha256="q", rows=[self.row])
        current = deepcopy(prior)
        current["rows"][0]["texts"][0] = "changed"
        current["rows"][0]["files"] = ["M.lean"]
        result = bench.compare(current, prior)
        self.assertEqual(result["unchanged_lean_by_kind"]["main"], 0)
        self.assertEqual(result["delta_pp"]["known"]["first"], 100)
        current["rows"][0]["gold"].reverse()
        with self.assertRaises(ValueError):
            bench.compare(current, prior)

    def test_frozen_questions(self):
        self.assertEqual(bench.digest(bench.BLIND), "b4346485f05208e248955a59271fded39e967dc915884008e3fe8f58df2b4fa2")
        self.assertEqual(len({target for _, _, target in bench.BLIND}), 12)
        self.assertEqual(len(bench.DEUTSCH), 12)
        self.assertEqual(len(bench.QUESTIONS), 12)
        self.assertEqual(sum(kind == "blind_de" for kind, _, _ in bench.BLIND), 6)
        with self.assertRaises(ValueError):
            bench.prompts([])
