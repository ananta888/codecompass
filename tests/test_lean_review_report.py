import copy
import json
import unittest
from pathlib import Path

from codecompass_slice.lean_roles import effective_temperature, role_config
from scripts.lean_review_report import compare, load, ratio, summarize


class ReviewAudit(unittest.TestCase):
    def setUp(self):
        self.rows = load(Path(__file__).resolve().parents[1] / "docs/lean-dory-answers.json")

    def test_baseline(self):
        result = summarize(self.rows)
        self.assertEqual(result["physical"]["calls"], 226)
        self.assertEqual(result["alternate"]["usage"]["calls"], 204)
        self.assertEqual(result["fallback"]["usage"]["calls"], 190)
        self.assertEqual(result["alternate"]["coverage"], 0)
        self.assertIsNone(ratio(0, 0))
        self.assertEqual(
            sum(max(sum(map(int, v["score"])) for k, v in c["review"].items() if "final" not in k) for c in self.rows),
            19,
        )

    def test_tampering(self):
        for key, value in (
            ("slot", 77),
            ("request_sha256", "x"),
            ("shared", False),
            ("tokens_predicted", 500),
            ("model", "other"),
        ):
            rows = copy.deepcopy(self.rows)
            rows[0]["alternate"]["calls"][0][key] = value
            with self.assertRaises(ValueError):
                summarize(rows)
        with self.assertRaises(ValueError):
            compare(self.rows, self.rows[1:])

    def test_third_temperature_only_for_creator_revision(self):
        profile = role_config({"creator": {"third_temperature": 0.8}})
        creator = profile["creator"]
        self.assertEqual([effective_temperature(creator, "revision", t) for t in range(4)], [0.6, 0.6, 0.8, 0.6])
        self.assertEqual(effective_temperature(creator, "retrieval", 2), 0.6)
        self.assertEqual(effective_temperature(profile["verifier"], "verify_creator", 2), 0)
        for t in (-1, 3, True, None, float("nan")):
            with self.assertRaises(ValueError):
                role_config({"creator": {"third_temperature": t}})
        with self.assertRaises(ValueError):
            role_config({"verifier": {"third_temperature": 0.8}})

    def test_track(self):
        p = Path(__file__).resolve().parents[1] / "docs/todo.codecompass-lean-xerj-training.json"
        track = json.loads(p.read_text(encoding="utf-8"))
        from collections import Counter
        from graphlib import TopologicalSorter

        tasks = track["tasks"]
        ids = [t["id"] for t in tasks]
        order = list(TopologicalSorter({t["id"]: t["depends_on"] for t in tasks}).static_order())
        self.assertCountEqual(ids, order)
        self.assertCountEqual(ids, [key for m in track["milestones"] for key in m["task_ids"]])
        self.assertEqual(len(tasks), track["tasks_status_summary"]["total"])
        self.assertEqual(Counter(t["status"] for t in tasks), Counter(track["tasks_status_summary"]["by_status"]))
