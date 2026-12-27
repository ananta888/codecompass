"""Model-free tests of the blinded control harness."""

import json
import unittest

from scripts.lean_blind_controls import LABELS, ROLES, evaluate, prepare


def fixture():
    return dict(
        scope="lexical_source_only",
        revision="a" * 40,
        cases=[
            dict(
                i=i,
                levels=dict(literal="exact α"),
                controls=[dict(gold=LABELS[k], expected="exact β" if k == "0" else "exact α") for k in LABELS],
            )
            for i in range(1, 13)
        ],
    )


class Judge:
    def __init__(self, model="qwen", vote=None):
        self.model = model
        self.vote = vote

    def request(self, role, messages, choices, *, limit, temperature):
        if (choices, limit, temperature) != (["0", "1", "2"], 1, 0):
            raise AssertionError("Expected deterministic tri-state vote")
        fields = json.loads(messages[1]["content"].splitlines()[0])
        if set(fields) != {"Quelltext", "Vorschlag"}:
            raise AssertionError("Unexpected metadata")
        source = fields["Quelltext"]
        choice = "2" if source is None else str(int(source == fields["Vorschlag"]))
        return dict(
            model=self.model,
            slot=ROLES.index(role),
            content=self.vote or choice,
            tokens_evaluated=3,
            tokens_predicted=1,
        )


class BlindTest(unittest.TestCase):
    def test_blind_and_seeded(self):
        report = fixture()
        tasks = prepare(report, 42)
        self.assertEqual(tasks, prepare(report, 42))
        self.assertNotEqual(tasks, prepare(report, 41))
        for _, _, _, messages in tasks:
            self.assertNotRegex(str(messages), "gold|qwen|dory|verifier|critic|supported|contradicted")
        self.assertEqual(len(tasks), 72)
        a = evaluate(Judge(), report, "qwen")
        b = evaluate(Judge("dory"), report, "dory", workers=1)
        self.assertEqual(a["calls"], b["calls"])
        self.assertEqual(a["total"]["correct"], 72)
        self.assertEqual(a["total"]["tokens_evaluated"], 216)
        self.assertEqual(a["by_role"]["critic"]["correct_abstentions"], 12)
        self.assertEqual(a["by_role"]["verifier"]["release_precision"], 1)
        self.assertFalse(a["answer_verified"])

    def test_constant_vote(self):
        a = evaluate(Judge(vote="0"), fixture(), "qwen")
        self.assertEqual(a["total"]["true_rejected"], 24)
        self.assertIsNone(a["total"]["release_precision"])
        self.assertEqual(a["total"]["coverage"], 0)
        b = evaluate(Judge(vote="1"), fixture(), "qwen")
        self.assertEqual(b["total"]["false_accepted"], 24)
        self.assertEqual(b["total"]["missing_accepted"], 24)
        self.assertEqual(b["total"]["accuracy"], 1 / 3)

    def test_controls_fail_closed(self):
        for bad in [Judge(vote="3"), Judge("dory")]:
            with self.assertRaises(RuntimeError):
                evaluate(bad, fixture(), "qwen")
        report = fixture()
        report["cases"][0]["controls"][0]["expected"] = "exact α"
        with self.assertRaises(ValueError):
            prepare(report, 42)
