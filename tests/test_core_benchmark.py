"""Contracts for the isolated general repository benchmark."""
import json
import unittest
import zipfile
from collections import Counter

from scripts import core_benchmark as bench


class CoreBenchmarkTests(unittest.TestCase):
    def test_frozen_queries_and_corpus(self):
        bench.check(bench.CORPUS, bench.CORPUS_SHA)
        rows = bench.questions()
        self.assertEqual(len({r["id"] for r in rows}), 48)
        self.assertEqual(len({r["query"] for r in rows}), 48)
        self.assertEqual(Counter(r["id"][0] for r in rows), dict(S=10, F=5, Q=15, A=8, N=10))
        with zipfile.ZipFile(bench.CORPUS) as source:
            names = set(source.namelist())
            self.assertNotIn("scripts/core_benchmark.py", names)
            self.assertNotIn("reports/core-questions.tsv", names)
            for row in rows:
                if row["id"].startswith("N"):
                    self.assertEqual(row["paths"], "-")
                else:
                    self.assertTrue(set(row["paths"].split("|")) <= names)
                    self.assertEqual("|" in row["paths"], row["id"].startswith("A"))

    def test_reciprocal_rank_and_missing_paths(self):
        result = bench.measure(["unrelated.py", "b.py"], "a.py|b.py")
        self.assertEqual(result, dict(top1=0, hit=1, recall=.5, rr=.5, complete=0))
        self.assertEqual(bench.measure([], "a.py")["rr"], 0)
        self.assertEqual(bench.measure([], "-"), {"empty": 1})
        self.assertEqual(bench.measure(["a.py"], "-"), {"empty": 0})

    def test_archived_baseline_replay(self):
        saved = json.loads((bench.REPORT / "core-baseline.json").read_text())
        actual = bench.run(True)
        for key in ("tree", "source_sha256", "questions_sha256", "k", "files", "stats", "rows"):
            self.assertEqual(saved[key], actual[key], key)
