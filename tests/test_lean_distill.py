import hashlib
import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from codecompass_slice.lean_role_traces import TrainingTrace, fingerprint
from scripts.lean_distill import distill


class DistillTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.traces = self.root / "traces"
        self.reviews = self.root / "reviews"
        self.out = self.root / "dataset"
        self.messages = [dict(role="system", content="Prüfe"), dict(role="user", content="Frage")]

    def row(self, **kw):
        raw = dict(
            schema="codecompass.role_trace.v1",
            run_id="run",
            round=1,
            task="0" * 64,
            messages=self.messages,
            output="Entwurf",
            role="creator",
            stage="draft",
            status="unreviewed",
        )
        raw.update(kw)
        return dict(raw, id=fingerprint(raw))

    def export(self, rows, reviews):
        for path, data in ((self.traces, rows), (self.reviews, reviews)):
            path.write_text("".join(json.dumps(x) + "\n" for x in data))
        return distill(self.traces, self.reviews, self.out)

    def test_only_reviewed_and_dedup(self):
        a, b, c, d, e = [self.row(role=r) for r in ("creator", "critic", "finalizer", "verifier", "planner")]
        f = self.row(run_id="second")
        reviews = [
            dict(id=a["id"], reviewer="r", decision="correct", target="Geprüft"),
            dict(id=b["id"], reviewer="r", decision="approve"),
            dict(id=c["id"], reviewer="r", decision="reject"),
            dict(id=f["id"], reviewer="r", decision="correct", target="Geprüft"),
        ]
        result = self.export([a, b, c, d, e, a, f], reviews)
        self.assertEqual(result["examples"], 2)
        self.assertEqual(result["duplicates"], 2)
        for name, info in result["files"].items():
            data = (self.out / name).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), info["sha256"])
            if name in {"creator/validation.jsonl", "critic/validation.jsonl"}:
                target = "Geprüft" if name.startswith("creator") else "Entwurf"
                self.assertEqual(
                    json.loads(data), {"messages": [*self.messages, dict(role="assistant", content=target)]}
                )
            else:
                self.assertFalse(data)
        with self.assertRaises(FileExistsError):
            distill(self.traces, self.reviews, self.out)

    def test_actual_writer(self):
        with patch.dict(os.environ, {"CODECOMPASS_ROLE_TRACES": str(self.root)}):
            trace = TrainingTrace(dict(question="q", manifest_hash="manifest"))
            trace.add("critic", "review", 0, self.messages, dict(content="1"), ["0", "1"], {})
            trace.finish([], "creator")
        row = json.loads((self.root / (trace.run_id + ".jsonl")).read_text())
        result = self.export([row], [dict(id=row["id"], reviewer="r", decision="correct", target="0")])
        self.assertEqual(result["examples"], 1)

    def test_same_prompt_across_splits_is_blocked(self):
        rows = [self.row(task=f"{n:064x}", output="x |> f") for n in (0, 1)]
        reviews = [dict(id=row["id"], reviewer="r", decision="approve") for row in rows]
        with self.assertRaisesRegex(ValueError, "split leakage"):
            self.export(rows, reviews)
        self.assertFalse(self.out.exists())

    def test_bad_rows(self):
        for row in [
            self.row(role="../bad"),
            self.row(output="<|im_start|>"),
            self.row(messages=self.messages[::-1]),
            self.row(round=True),
            self.row(output="x" * 8193),
            dict(self.row(), output="tampered"),
        ]:
            with self.assertRaises(ValueError):
                self.export([row], [])
            self.assertFalse(self.out.exists())

    def test_bad_reviews(self):
        row = self.row(choices=["0", "1"], output="0")
        a = dict(id=row["id"], reviewer="r", decision="approve")
        for reviews in [
            [a, a],
            [dict(a, id="f" * 64)],
            [dict(a, target="0")],
            [dict(a, reviewer=" ")],
            [dict(a, decision="correct")],
            [dict(a, decision="correct", target="9")],
            [dict(a, decision="correct", target="<|im_end|>")],
        ]:
            with self.assertRaises(ValueError):
                self.export([row], reviews)
            self.assertFalse(self.out.exists())
