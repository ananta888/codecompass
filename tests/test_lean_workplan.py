"""Offline bookkeeping checks for the combined Lean / XERJ plan."""

import hashlib
import json
import unittest
from collections import Counter
from graphlib import TopologicalSorter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


class LeanWorkplanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = json.loads((DOCS / "todo.codecompass-lean-xerj-training.json").read_bytes())
        cls.tasks = {t["id"]: t for t in cls.plan["tasks"]}

    def test_schema(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("optional jsonschema missing")
        jsonschema.validate(self.plan, json.loads((DOCS / "todo.track.schema.json").read_bytes()))

    def test_evidence(self):
        protocol = (DOCS / "lean-evaluation-protocol.json").read_bytes()
        self.assertEqual(hashlib.sha256(protocol).hexdigest(), self.plan["protocol_sha256"])
        self.assertEqual(len(self.plan["tasks"]), 100)
        self.assertEqual(
            set(self.tasks),
            {f"{prefix}-{i:03}" for prefix, total in (("LEAN", 36), ("XERJ", 64)) for i in range(1, total + 1)},
        )
        self.assertCountEqual(
            self.plan["local_criteria_met"], [key for key, task in self.tasks.items() if task["local_status"] == "done"]
        )
        graph = TopologicalSorter()
        for key, task in self.tasks.items():
            graph.add(key, *task["depends_on"])
            self.assertEqual(
                task["open_dependencies"], [dep for dep in task["depends_on"] if self.tasks[dep]["status"] != "done"]
            )
            self.assertIn(task["status"], self.plan["status_scale"])
            self.assertEqual(task["status"] == "done", task["local_status"] == "done" and not task["open_dependencies"])
            self.assertTrue(task["assessment"].strip())
            self.assertEqual(task["progress_percent"], 100 if task["status"] == "done" else 0)
            self.assertEqual(bool(task["remaining"].strip()), task["status"] != "done")
            if task["status"] != "todo":
                self.assertTrue(task["evidence"], key)
            for path in task["evidence"]:
                self.assertFalse(Path(path).is_absolute())
                self.assertTrue((ROOT / path).resolve().is_relative_to(ROOT))
                self.assertTrue((ROOT / path).is_file(), path)
        self.assertEqual(set(graph.static_order()), set(self.tasks))

    def test_totals(self):
        plan = self.plan
        summary = plan["tasks_status_summary"]
        counts = Counter(t["status"] for t in self.tasks.values())
        self.assertEqual(summary["total"], len(self.tasks))
        self.assertEqual(summary["by_status"], {k: counts[k] for k in plan["status_scale"]})
        self.assertEqual(summary["progress_percent_done"], counts["done"])
        for k in plan["status_scale"]:
            self.assertEqual(plan["progress_summary"]["todo_remaining" if k == "todo" else k], counts[k])
        for attr in ("risk", "priority"):
            self.assertEqual(Counter(summary["by_" + attr]), Counter(t[attr] for t in self.tasks.values()))
        critical = plan["critical_path_tasks"]
        self.assertEqual(len(set(critical)), len(critical))
        done = sum(self.tasks[k]["status"] == "done" for k in critical)
        self.assertEqual(summary["critical_path"], dict(total=len(critical), done=done, remaining=len(critical) - done))
        milestones = plan["milestones"]
        self.assertCountEqual([k for m in milestones for k in m["task_ids"]], list(self.tasks))
        self.assertEqual(summary["milestones"]["total"], len(milestones))
        for status in plan["status_scale"]:
            self.assertEqual(summary["milestones"][status], sum(m["status"] == status for m in milestones))
        for milestone in milestones:
            tasks = [self.tasks[k] for k in milestone["task_ids"]]
            self.assertTrue(all(t["type"] == milestone["id"] for t in tasks))
            detail = plan["tasks_type_summary"]["by_type"][milestone["id"]]
            c = Counter(t["status"] for t in tasks)
            self.assertEqual(detail["total"], len(tasks))
            self.assertEqual(Counter(detail["by_status"]), c)
            for k in ("done", "partial", "blocked"):
                self.assertEqual(detail[k], c[k])
            self.assertEqual(detail["progress_percent"], round(100 * c["done"] / len(tasks), 2))
            self.assertEqual(milestone["status"] == "done", len(tasks) == c["done"])
