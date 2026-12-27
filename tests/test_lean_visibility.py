"""Synthetic source probes and checks against the digest-only audit."""

import json
import tempfile
import unittest
import zipfile
from collections import Counter
from pathlib import Path

from codecompass_slice.lean_role_traces import fingerprint
from scripts.lean_visibility import ROOT, locate, read_views, render


class Visibility(unittest.TestCase):
    def setUp(self):
        self.node = dict(number=1, statement="s", body="abc t", steps=[dict(text="abc t extra")])

    def test_false_positive_in_another_declaration(self):
        r = locate("abc", self.node, {1: "xyz", 2: "abc"}, {1: "xyz", 2: "abc"})
        self.assertFalse(r["visible"])
        self.assertTrue(r["other_source_only"])
        self.assertEqual(r["first_loss"], "field_selection")

    def test_first_loss(self):
        self.assertEqual(locate("abc", self.node, {}, {})["first_loss"], "not_visited")
        clipped = locate("abc", self.node, {1: "abc"}, {1: "a…"})
        self.assertEqual(clipped["first_loss"], "render_limit")
        self.assertTrue(clipped["shortened"])
        hidden = locate("extra", self.node, {1: "abc t"}, {1: "abc t"})
        self.assertTrue(hidden["also_in_steps"])
        self.assertEqual(hidden["first_loss"], "chain_fields")
        self.assertTrue(locate("abc", self.node, {1: "abc t"}, {1: "abc t"})["visible"])

    def test_exact_rendering(self):
        tree = dict(nodes=[dict(self.node, name="goal", uses=[])], order=[1])
        plan = dict(ncm=dict(selected="off"), visited=[1], trace=[])
        actual = "[1] goal\ns := abc t"
        self.assertEqual(render(tree, "verifier", plan, actual)[1], {1: actual})
        with self.assertRaises(ValueError):
            render(tree, "verifier", plan, actual + " ")

    def test_only_sources_field_counts(self):
        task = fingerprint("test")
        payload = dict(question="Test", sources="actual", candidate="misleading")
        row = dict(
            schema="codecompass.role_trace.v1",
            run_id="run",
            task=task,
            manifest="m",
            previous=None,
            index=0,
            role="critic",
            stage="review",
            round=0,
            status="unreviewed",
            output="1",
            messages=[dict(role="system", content="misleading"), dict(role="user", content=json.dumps(payload))],
        )
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "input.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("candidates.jsonl", json.dumps(dict(row, id=fingerprint(row))))
            views, _ = read_views(path)
            self.assertEqual(views, {(task, "m", "critic"): "actual"})
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("candidates.jsonl", json.dumps(dict(row, id=fingerprint(row), output="0")))
            with self.assertRaises(ValueError):
                read_views(path)

    def test_digest_report(self):
        report = json.loads((ROOT / "docs/lean-visibility.json").read_text(encoding="utf-8"))
        self.assertEqual(len(report["probes"]), report["fragments"])
        for role, totals in report["by_role"].items():
            self.assertEqual(totals, Counter(p["roles"][role]["first_loss"] for p in report["probes"]))
        for p in report["probes"]:
            self.assertRegex(p["fragment_sha256"], r"^[a-f0-9]{64}$")
            self.assertNotIn("text", p)
