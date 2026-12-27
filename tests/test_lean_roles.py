import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from codecompass_slice.lean_roles import _pipeline, role_config


class RoleTests(unittest.TestCase):
    def setUp(self):
        self.reply = dict(manifest_hash="abc", question="lemma", lean_chain={})
        self.calls = []
        self.answers = ["0", "Independent [1]", "Draft [1]", "1", "1", "1", "2"]
        self.settings = role_config()
        self.bundle = dict(
            context="text [1]",
            messages=[{}],
            citations=[dict(number=1)],
            visited=[1],
            warnings=[],
            verification=dict(status="verified"),
        )

    def request(self, role, messages, choices, **kwargs):
        self.calls.append((role, json.loads(messages[1]["content"]), kwargs))
        return dict(content=self.answers.pop(0), tokens_evaluated=3, tokens_predicted=1, stop_type="stop", slot=0)

    def pipeline(self):
        with patch("codecompass_slice.lean_role_context.role_context", return_value=self.bundle):
            return _pipeline(self.reply, self.settings, self, {})

    def test_review_v2_distinguishes_missing_evidence(self):
        self.settings = role_config({"creator": {"evidence_review": True}})
        self.answers = ["0", "Bad", "First [1]", "2", "3", "Better [1]", "1", "1", "1"]
        result = self.pipeline()
        self.assertEqual(result["team"][2]["reason"], "missing_evidence")
        self.assertEqual(result["artifacts"]["verdicts"][0]["vote"], "insufficient")
        self.assertEqual(result["content"], "Better [1]")
        self.assertFalse(result["answer_verified"])

    def test_evidence_veto_distinct_from_raw_vote(self):
        self.settings = role_config({"creator": {"evidence_review": True, "retries": 0}})
        self.answers = ["0", "Bad", "Draft [1, 2]", "1"]
        self.bundle["citations"].append({"number": 2})

        def view(reply, role, *args, **kwargs):
            if role == "critic":
                return dict(self.bundle, citations=[dict(number=1)])
            return self.bundle

        with patch("codecompass_slice.lean_role_context.role_context", side_effect=view):
            result = _pipeline(self.reply, self.settings, self, {})
        v = result["artifacts"]["verdicts"][0]
        self.assertEqual((v["vote"], v["host_error"]), ("supported", "citations"))
        self.assertEqual(result["status"], "abstained")
        with self.assertRaises(ValueError):
            role_config({"creator": {"evidence_review": 1}})

    def test_review_unknown_or_wrong_cannot_approve(self):
        self.settings = role_config({"creator": {"evidence_review": True, "retries": 0}})
        self.answers = ["0", "Independent [1]", "Draft [1]", "1", "2", "0"]
        result = self.pipeline()
        self.assertEqual(result["status"], "abstained")
        self.assertEqual(
            [v["vote"] for v in result["artifacts"]["verdicts"]], ["supported", "insufficient", "contradicted"]
        )
        self.assertFalse(any(c[0] == "finalizer" for c in self.calls))

    def test_isolation_and_selection(self):
        result = self.pipeline()
        self.assertEqual(self.calls[1][0], "critic")
        self.assertEqual(set(self.calls[1][1]), {"sources", "question"})
        self.assertNotIn("Independent", str(self.calls[2]))
        self.assertEqual(self.calls[2][2]["temperature"], 0.6)
        self.assertEqual(result["content"], "Draft [1]")
        self.assertEqual(result["tokens_evaluated"], 21)
        self.assertFalse(result["answer_verified"])

    def test_team_revision_checked_again(self):
        self.answers = ["0", "Weak [1]", "Draft [1]", "1", "0", "0", "3", "Correction [1]", "1", "1", "1"]
        result = self.pipeline()
        self.assertEqual(result["content"], "Correction [1]")
        self.assertEqual(
            self.calls[7][1]["feedback"],
            dict(round=0, sender="verifier", recipient="creator", kind="feedback", reason="factor", sources=[1]),
        )
        self.assertEqual(self.calls[7][1]["previous"], "Draft [1]")
        self.assertEqual(self.calls[8][1]["draft"], "Correction [1]")
        self.assertEqual(self.calls[9][1]["candidate"], "Correction [1]")
        self.assertEqual(self.calls[10][1]["answers"], {"1": "Correction [1]"})
        self.assertEqual(result["artifacts"]["creator"]["rejected"], "verifier")
        self.assertEqual(result["team"][-1]["reason"], "selected")

    def test_critic_feedback_and_repeat_stop(self):
        self.settings["creator"]["retries"] = 3
        self.answers = ["0", "Bad", "Draft [1]", "0", "2", "Draft [1]"]
        result = self.pipeline()
        self.assertEqual(self.calls[-1][1]["feedback"]["sender"], "critic")
        self.assertEqual(result["status"], "abstained")
        self.assertEqual(result["team"][-2]["reason"], "duplicate")

    def test_finalizer_feedback_and_rejection(self):
        self.answers = ["0", "Bad", "Draft [1]", "1", "1", "0", "Revised [1]", "1", "0"]
        result = self.pipeline()
        self.assertEqual(self.calls[6][1]["feedback"]["sender"], "finalizer")
        self.assertEqual(result["status"], "abstained")
        self.assertEqual(result["artifacts"]["revisions"][0]["rejected"], "verifier")

    def test_shared_feedback_recall_excludes_blind_critic(self):
        with TemporaryDirectory() as root, patch.dict(os.environ, {"CODECOMPASS_ROLE_MEMORY": root}):
            self.settings = role_config({"creator": {"memory": "recall", "retries": 0}})
            for _ in range(2):
                self.answers = ["0", "Bad", "Draft [1]", "0"]
                self.pipeline()
            self.assertNotIn("earlier_feedback", self.calls[5][1])
            self.assertEqual(self.calls[6][1]["earlier_feedback"][0]["sender"], "critic")
            self.assertNotIn("Draft", str(self.calls[6]))
            self.assertEqual(len(list((Path(root) / "team").glob("*/last.json"))), 1)

    def test_veto_and_invalid_evidence(self):
        self.settings["creator"]["retries"] = 0
        for answers in (
            ["0", "Oops [2]", "Draft [1]", "0"],
            ["0", "Independent [1]", "No evidence", "0"],
            ["0", "Oops [4]", "No evidence"],
            ["0", "Independent [1]", "No evidence", "1", "0"],
        ):
            self.answers = answers
            self.assertEqual(self.pipeline()["status"], "abstained")
            self.assertEqual(self.answers, [])

    def test_verification_required(self):
        self.bundle["verification"] = {"status": "timeout"}
        with self.assertRaises(RuntimeError):
            self.pipeline()
        self.assertFalse(self.calls)

    def test_invalid_settings(self):
        for change in (
            {"retries": 4},
            {"thinking": 1025},
            {"temperature": True},
            {"limit": 0},
            {"depth": 5},
            {"ncm": "bad"},
            {"rlm": "bad"},
            {"slot": 1},
            {"budget": 11},
            {"temperature": float("nan")},
            {"memory": "../"},
        ):
            with self.assertRaises(ValueError):
                role_config({"critic": change})
        with self.assertRaises(ValueError):
            role_config({"unknown": {}})

    def test_private_notes(self):
        with TemporaryDirectory() as root, patch.dict(os.environ, {"CODECOMPASS_ROLE_MEMORY": root}):
            self.settings = role_config({"creator": {"memory": "recall"}, "critic": {"memory": "write"}})
            for question in ("lemma", "lemma", "different"):
                self.reply["question"] = question
                self.answers = ["0", "Independent [1]", "Draft [1]", "1", "1", "1", "2"]
                self.pipeline()
            self.assertIn("previous_source_ids", self.calls[9][1])
            for i in (1, 2, 8, 15, 16):
                self.assertNotIn("previous_source_ids", self.calls[i][1])
            for role, other in (("critic", "Draft"), ("creator", "Independent")):
                notes = list((Path(root) / role).glob("*/last.json"))
                self.assertEqual(len(notes), 2)
                self.assertNotIn(other, notes[0].read_text())
            self.assertFalse((Path(root) / "planner").exists())


@unittest.skipUnless(os.getenv("CODECOMPASS_TEST_SLOT_SERVER"), "requires local five-slot server and Lean")
class LiveTeamTest(unittest.TestCase):
    def test_isolated_roles_with_memory(self):
        from codecompass_slice.indexer import RepositoryIndexer
        from codecompass_slice.lean_roles import run_roles
        from codecompass_slice.query_service import SliceQueryService

        with TemporaryDirectory() as tmp:
            src = Path(tmp) / "source"
            src.mkdir()
            (src / "Tiny.lean").write_text("lemma tinyBase : True := by trivial\nlemma tinyTop : True := tinyBase\n")
            args = dict(repo_root=src, index_path=src.parent / "index.json")
            RepositoryIndexer(**args).index()
            reply = SliceQueryService(**args).query("Explain tinyTop.", limit=5)
            root = src.parent / "notes"
            with patch.dict(os.environ, {"CODECOMPASS_ROLE_MEMORY": str(root)}):
                for _ in range(2):
                    out = run_roles(
                        reply,
                        os.environ["CODECOMPASS_TEST_SLOT_SERVER"],
                        config={"creator": {"memory": "recall", "ncm": "native", "limit": 40}},
                    )
                    journal = next((root / "team").glob("*/last.json"))
                    self.assertEqual(json.loads(journal.read_text())["events"], out["team"])
                    self.assertEqual(out["verification"]["status"], "verified")
                    self.assertEqual(out["team"][-1]["kind"], "decision")
                    self.assertLessEqual(len(out["artifacts"]["revisions"]), 1)
                    self.assertFalse((root / "critic").exists())
