import copy
import json
import random
import unittest
from dataclasses import replace
from unittest.mock import patch

from codecompass_slice.xerj_reader import calibration, replay
from scripts.xerj_reader import ENGINE, fixtures, score


class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.items = {k: (r, g) for k, _, r, g in fixtures()}

    def check(self, name, edit, expected):
        request, gold = self.items[name]
        obj = copy.deepcopy(gold)
        edit(obj)
        self.assertEqual(replay(request, json.dumps(obj).encode()), expected)

    def test_selftest(self):
        summary = score({k: g for k, (_, g) in self.items.items()}, ENGINE)
        self.assertEqual(list(summary["outcomes"].values()).count("matched"), 9)
        self.assertEqual(list(summary["outcomes"].values()).count("abstained"), 6)
        self.assertIsNone(summary["calibration"]["ece"])
        self.assertIsNone(summary["curve"])

    def test_wrong_semantics_right_arithmetic(self):
        def wrong(row):
            row["program"]["op"] = "days_inclusive"
            row["answer"]["value"] = 162

        self.check("contract", wrong, "wrong_operation")
        self.check("invoice", lambda r: r["answer"].update(value=12.15), "wrong_value")
        self.check("ats", lambda r: r["answer"].update(value=0), "wrong_value")
        self.check("dst", lambda r: r["answer"].update(value=7200), "wrong_value")

    def test_scope_and_forged_spans(self):
        for field in ("document", "scope", "revision", "engine", "schema"):
            self.check("lean", lambda r: r.update({field: "other"}), "binding")
        self.check("lean", lambda r: r["program"]["args"].reverse(), "span")
        self.check("lean", lambda r: r["program"]["args"][0].update(start=True), "span")
        self.check("cv", lambda r: r["program"]["args"][0].update(quote="Python"), "span")
        request, gold = self.items["lean"]
        self.assertEqual(
            replay(replace(request, document=request.document + " "), json.dumps(gold).encode()), "binding"
        )

    def test_blocked_inputs(self):
        with patch("builtins.open", side_effect=AssertionError), patch("socket.socket", side_effect=AssertionError):
            self.check("n8n", lambda r: r["program"].update(op="run"), "program")
            self.check("n8n", lambda r: r.update(url="http://invalid"), "binding")
            self.check("n8n", lambda r: r["program"]["args"][0].update(literal="99"), "span")
            self.check("n8n", lambda r: None, "matched")
        self.check("partial", lambda r: r.update(status="answer", abstain=None), "unsupported_claim")
        self.check("ocr", lambda r: r.update(abstain="contradiction"), "unexpected_abstention")
        self.check("contract", lambda r: r.update(confidence=True), "schema")
        self.check("contract", lambda r: r.update(confidence=float("nan")), "schema")
        self.check(
            "contract", lambda r: r.update(status="error", answer=None, program=None, error="timeout"), "provider_error"
        )

    def test_bounds_and_malformed_data(self):
        request, gold = self.items["contract"]
        self.assertEqual(replay(request, b" " * 8193), "budget")
        self.assertEqual(replay(request, b"[" * 2000 + b"]" * 2000), "budget")
        self.assertEqual(replay(request, b'{"a":1,"a":2}'), "invalid")
        self.assertEqual(replay(request, b"\xff"), "invalid")
        rng = random.Random(22)
        for _ in range(500):
            key = rng.choice(sorted(gold))
            item = dict(gold)
            item[key] = rng.choice([{}, [], True, 0.2, "", ["unsupported"], {"op": "run"}, -1])
            if key == "confidence" and item[key] == 0.2:
                continue
            self.assertNotEqual(replay(request, json.dumps(item).encode()), "matched")

    def test_arithmetic_limits(self):
        request, gold = self.items["invoice"]
        for left, right in [("999999999999,99 EUR", "0,01 EUR"), ("1,23 USD", "0,01 EUR"), ("1,00 EUR", "0.01 EUR")]:
            source = left + " " + right
            new = replace(request, document=source, ranges=((0, len(left)), (len(left) + 1, len(source))))
            row = dict(gold, **new.binding())
            row["program"] = dict(op=request.operation, args=new.spans())
            self.assertEqual(replay(new, json.dumps(row).encode()), "invalid")

    def test_metrics_and_incomplete_batches(self):
        self.assertEqual(calibration([(1.0, True), (0.5, False)]), dict(n=2, brier=0.125, ece=0.25))
        with self.assertRaises(ValueError):
            score({}, ENGINE)
        with self.assertRaises(ValueError):
            calibration([(float("inf"), False)])
        rows = {k: g for k, (_, g) in self.items.items()}
        rows["invoice"]["confidence"] = 0.99
        rows["invoice"]["answer"]["value"] = "9.00"
        rows["ats"]["confidence"] = 0.8
        report = score(rows, ENGINE)
        self.assertEqual(report["curve"][0]["risk"], 0.5)
        self.assertEqual(report["curve"][-1]["risk"], 1)
