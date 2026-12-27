import json
import unittest
from collections import Counter

from scripts.lean_complete_corpus import ROOT, load, previous, validate
from scripts.lean_complete_data import samples


class CompleteCorpus(unittest.TestCase):
    def test_inventory(self):
        docs = ROOT / "docs"
        report = json.loads((docs / "lean-complete-audit.json").read_text())
        a = load(docs)
        validate(a)
        old = previous(docs)
        initial = set(report["intro"])
        self.assertEqual(len(initial | {r["key"] for r in a + old}), 7088)
        self.assertEqual(Counter(r["stage"] for r in a), report["split"])
        old_paths = {key.split(":")[1] for key in initial | {r["key"] for r in old}}
        self.assertFalse(old_paths & {r["path"] for r in a if r["stage"] != "train"})
        self.assertEqual(sum(r["linked"] for r in a), 5137)
        self.assertEqual(len({json.loads(s)["question"] for s in samples(a).splitlines()}), 5877)
        self.assertEqual(len(set(r["explanation"] for r in a)), 5877)
        with self.assertRaises(ValueError):
            validate([dict(a[0], options=[1201] * 4), *a[1:]])
        with self.assertRaises(ValueError):
            validate([dict(a[0], url="wrong"), *a[1:]])
