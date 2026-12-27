import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from scripts.lean_hot_head import HeadBank
from scripts.lean_thousand import ROOT, cards_from, check, rows


class ThousandTests(unittest.TestCase):
    def test_source_links_and_splits(self):
        docs = ROOT / "docs"
        cards = cards_from(docs)
        audit = json.loads((docs / "lean-1000-audit.json").read_text())
        checks = check(cards, docs)
        self.assertEqual(set(audit["example_axioms"]), {f"Quiz{j}.card{i}" for j, ids in checks.items() for i in ids})
        for j in range(8):
            pack = list(map(json.loads, rows(cards[125 * j : 125 * j + 125]).splitlines()))
            self.assertEqual(len({r["i"] for r in pack}), 150)
            self.assertEqual(sum(r["split"] == "test" for r in pack), 12)
            self.assertEqual(sum(r["split"] == "validation" for r in pack), 13)
        with self.assertRaises(ValueError):
            check([dict(cards[0], key=cards[-1]["key"]), *cards[1:]], docs)
        with self.assertRaises(ValueError):
            check([dict(cards[0], check_line=1), *cards[1:]], docs)

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "optional numpy")
    def test_switch(self):
        import numpy as np

        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "head.npz"
            bank = HeadBank("a", 2, 3)
            for i in (1, 2):
                np.savez(p, A=np.ones((2, 8)), B=np.full((8, 1), i), columns=[1], scale=2, model="a")
                digest = hashlib.sha256(p.read_bytes()).hexdigest()
                bank.add(str(i), p, digest)
            base = np.zeros(3)
            for name, expected in [("1", 8), ("2", 16), ("1", 8), (None, 0)]:
                np.testing.assert_array_equal(bank.project(name, [1, 1], base), [0, expected, 0])
            np.testing.assert_array_equal(base, [0, 0, 0])
            with self.assertRaises(ValueError):
                bank.add("3", p, "bad")
            with self.assertRaises(ValueError):
                HeadBank("b", 2, 3).add("1", p, digest)
            with self.assertRaises(KeyError):
                bank.project("missing", [1, 1], base)
