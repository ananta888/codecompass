import copy
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.lean_verdict_training import paired, write_dataset


class VerdictTests(unittest.TestCase):
    def samples(self, votes):
        return dict(
            scope="lexical_source_only",
            revision="test",
            model="same",
            temperature=0,
            labels=list("012"),
            calls=[
                dict(
                    i=i,
                    role="verifier",
                    prompt_sha256=str(i),
                    gold=str(i),
                    vote=v,
                    tokens_evaluated=20,
                    tokens_predicted=1,
                )
                for i, v in enumerate(votes)
            ],
        )

    def test_correcting_false_negative_does_not_excuse_false_positive(self):
        rejected = self.samples("002")
        good = paired(rejected, self.samples("012"))["verifier"]
        self.assertTrue(good["fewer_false_negatives_without_tradeoff"])
        self.assertEqual(good["delta"]["false_negative"], -1)
        for votes in ("112", "011", "010"):
            result = paired(rejected, self.samples(votes))["verifier"]
            self.assertFalse(result["fewer_false_negatives_without_tradeoff"])
        self.assertIsNone(good["before"]["release_precision"])

    def test_pair_integrity(self):
        before = self.samples("012")
        for field in ("prompt_sha256", "gold"):
            after = copy.deepcopy(before)
            after["calls"][0][field] = "changed"
            with self.assertRaises(ValueError):
                paired(before, after)
        with self.assertRaises(ValueError):
            paired(before, self.samples("00"))

    def test_distinct_held_out_examples(self):
        with TemporaryDirectory() as d:
            root = Path(d) / "dataset"
            info = write_dataset(root)
            self.assertEqual(len(info["files"]), 4)
            for path, metadata in info["files"].items():
                rows = [json.loads(line)["messages"] for line in (root / path).read_text().splitlines()]
                self.assertEqual(len(rows), metadata["rows"])
                labels = [messages[-1]["content"] for messages in rows]
                for k in "012":
                    self.assertEqual(labels.count(k), len(rows) // 3)
