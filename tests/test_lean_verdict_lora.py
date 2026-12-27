"""Model-free CPU trial contract tests."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import lean_verdict_lora as lv
from scripts.lean_verdict_training import generated, write_dataset


class VerdictTrial(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.ds = self.root / "inputs"
        write_dataset(self.ds)

    def test_exact_fixtures(self):
        data = lv.fixtures(self.ds)
        self.assertEqual(len(data["train"]), 48)
        self.assertEqual(len(data["validation"]), 12)
        self.assertEqual({row[1] for rows in data.values() for row in rows}, {"verifier"})
        for split in data:
            self.assertEqual({r[2] for r in data[split]}, set(lv.LABELS))

    def test_no_custom_training(self):
        path = self.ds / "verifier/train.jsonl"
        path.write_text(path.read_text().replace("Example17", "Example19"))
        meta = self.ds / "manifest.json"
        obj = json.loads(meta.read_text())
        obj["files"]["verifier/train.jsonl"]["sha256"] = lv.sha(path)
        meta.write_text(json.dumps(obj))
        with self.assertRaises(ValueError):
            lv.fixtures(self.ds)

    def test_fixed_controls_and_overlap(self):
        fake = generated(700, 12)
        rows = lv.heldout(fake, set())
        self.assertEqual(len(rows), 36)
        with self.assertRaises(ValueError):
            lv.heldout(fake, {lv.fingerprint(rows[0][3])})
        with self.assertRaises(ValueError):
            lv.heldout(generated(700, 11), set())
        fake["cases"][1]["i"] = fake["cases"][0]["i"]
        with self.assertRaises(ValueError):
            lv.heldout(fake, set())

    def test_never_truncate(self):
        rows = lv.heldout(generated(700, 12), set())

        class Tokenizer:
            @staticmethod
            def encode(prompt, add_special_tokens):
                return [1] * (lv.PLAN["max_tokens"] + 1)

        with self.assertRaises(ValueError):
            lv.encode(Tokenizer(), rows)

    def test_paired_metric_counts(self):
        rows = lv.heldout(generated(700, 12), set())
        ids = [[1, 2]] * 36
        before = lv.evaluate(rows, ids, [0] * 36, "a")
        after = lv.evaluate(rows, ids, [r[2] for r in rows], "a")
        result = lv.paired(before, after)["verifier"]
        self.assertTrue(result["fewer_false_negatives_without_tradeoff"])
        self.assertEqual(result["fixed"], 24)
        self.assertEqual(result["delta"]["false_negative"], -12)
        after = lv.evaluate(rows, ids, [1] * 36, "a")
        result = lv.paired(before, after)["verifier"]
        self.assertFalse(result["fewer_false_negatives_without_tradeoff"])
        self.assertEqual(result["delta"]["false_positive"], 12)
        self.assertEqual(result["delta"]["unsupported_release"], 12)

    def test_weight_pin_and_no_overwrite(self):
        p = self.root / "mock"
        p.mkdir()
        (p / "config.json").write_text("1")
        with self.assertRaises(ValueError):
            lv.verify_model(p)
        with patch.object(lv, "DIGESTS", {"config.json": lv.sha(p / "config.json")}):
            lv.verify_model(p)
            (p / "extra").touch()
            with self.assertRaises(ValueError):
                lv.verify_model(p)
        with self.assertRaises(FileExistsError):
            lv.run(base=p, dataset=self.ds, claims=None, output=p)
