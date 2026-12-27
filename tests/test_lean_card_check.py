import json
import unittest

from scripts.lean_card_check import ROOT, check, rows


class CardTests(unittest.TestCase):
    def test_examples(self):
        docs = ROOT / "docs"
        cards = json.loads((docs / "lean-cards.json").read_text())
        audit = json.loads((docs / "lean-card-checks.json").read_text())
        self.assertEqual(check(cards, docs), audit["card_files"])
        self.assertEqual(len(audit["example_axioms"]), 200)
        for j, body in rows(cards):
            records = list(map(json.loads, body.splitlines()))
            self.assertEqual(len({r["i"] for r in records}), 60)
            self.assertEqual(sum(r["split"] == "test" for r in records), 5)
            self.assertEqual(sum(r["split"] == "validation" for r in records), 5)
            self.assertEqual(min(r["i"] for r in records), 50 * j + 1)
        with self.assertRaises(ValueError):
            check([cards[0]] * 200, docs)
        with self.assertRaises(ValueError):
            check([dict(cards[0], url="wrong"), *cards[1:]], docs)
