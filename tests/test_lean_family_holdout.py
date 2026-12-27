"""Model-free holdout tests. The external compiler is used only by the explicit replay CLI."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.lean_family_holdout import COUNT, ROOT, SOURCE, audit, evaluate, metrics, sample

SOURCE_TEXT = """namespace List
theorem alpha : 1 = 1 := rfl
theorem beta : 2 ≤ 3 := by decide
theorem gamma :
  1 = 1 := by rfl
-- theorem fake : 3 = 3 := rfl
end List
"""


class FamilyHoldoutTests(unittest.TestCase):
    def test_sampler_independent_of_subject(self):
        with patch("scripts.lean_family_holdout.check", side_effect=AssertionError):
            a, n = sample(SOURCE_TEXT, "List", 2)
            self.assertEqual(n, 2)
            self.assertEqual(a, sample(SOURCE_TEXT, "List", 2)[0])
            self.assertEqual({t[2] for t in a}, {"alpha", "beta"})
            for _, _, _, original, altered in a:
                self.assertEqual(sum(a != b for a, b in zip(original, altered, strict=True)), 1)
            with self.assertRaises(ValueError):
                sample(SOURCE_TEXT, "List", 3)

    def test_missing_source_retained_and_no_text_export(self):
        selected = {"List": sample(SOURCE_TEXT, "List", 2)[0]}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            missing = evaluate(root, selected)
            self.assertEqual(metrics(missing)["n"], 6)
            self.assertEqual(metrics(missing)["errors"], 4)
            file = root / "Init/Data/List/Lemmas.lean"
            file.parent.mkdir(parents=True)
            file.write_text(SOURCE_TEXT, encoding="utf-8")
            actual = evaluate(root, selected)
            self.assertEqual(metrics(actual)["correct"], 6)
            self.assertNotIn("theorem alpha", json.dumps(actual))
            self.assertNotIn("1 ≠ 1", json.dumps(actual, ensure_ascii=False))

    def test_untrusted_term_cannot_reach_lean(self):
        with patch("scripts.lean_family_holdout.subprocess.run") as invoked:
            with self.assertRaises(ValueError):
                audit(Path("unused"), ["Int.example\n#print axioms Nat.add"])
            invoked.assert_not_called()

    def test_report_consistency(self):
        report = json.loads((ROOT / "docs/lean-family-holdout.json").read_text(encoding="utf-8"))
        self.assertEqual(report["source_sha256"], SOURCE)
        self.assertEqual(report["aggregate"], metrics(report["cases"]))
        self.assertEqual(len(set(c["name"] for c in report["cases"])), COUNT * len(SOURCE))
        self.assertEqual(report["imported_names"], COUNT * len(SOURCE))
        self.assertFalse(report["answer_verified"])
        self.assertFalse(report["proof_replayed"])
        for c in report["cases"]:
            self.assertRegex(c["imported"]["signature_sha256"], r"^[a-f0-9]{64}$")
            self.assertCountEqual(
                [p["gold"] for p in c["probes"]], ["supported", "contradicted", "insufficient_evidence"]
            )
