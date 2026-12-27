import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from codecompass_slice.lean_role_memory import RoleMemory
from codecompass_slice.lean_roles import role_config


class TeamJournalTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(os.environ, {"CODECOMPASS_ROLE_MEMORY": tmp.name})
        env.start()
        self.addCleanup(env.stop)
        self.event = dict(
            round=1, sender="critic", recipient="creator", kind="feedback", reason="factor", sources=[1, 3]
        )
        self.reply = dict(manifest_hash="manifest", question="lemma", lean_chain={"nodes": []})

    def memory(self, mode="recall", **changes):
        settings = role_config({"creator": {"memory": mode}, "critic": {"memory": "write"}})
        return RoleMemory({**self.reply, **changes}, settings)

    def test_only_creator_opt_in_and_matching_snapshot(self):
        disabled = self.memory("off")
        disabled.save_team([self.event])
        self.assertFalse((self.root / "team").exists())
        self.assertEqual(disabled.recall_team(), [])
        writer = self.memory("write")
        writer.save_team([self.event])
        self.assertEqual(writer.recall_team(), [])
        self.assertEqual(self.memory().recall_team(), [self.event])
        for changes in (dict(question="other"), dict(manifest_hash="other"), dict(lean_chain={"nodes": [1]})):
            self.assertEqual(self.memory(**changes).recall_team(), [])
        self.assertEqual(writer.team_path.stat().st_mode & 0o077, 0)
        self.assertEqual(writer.paths["creator"].parent.name, writer.team_path.parent.name)
        self.assertNotIn("team", writer.paths)
        self.assertFalse(writer.paths["creator"].exists())

    def test_scope_model_and_profile_isolation(self):
        settings = role_config({"creator": {"memory": "recall"}})

        def memory(alias):
            return RoleMemory(self.reply, settings, routes={"creator": {"model": alias}})

        memory("a").save_team([dict(self.event, reason="missing_evidence")])
        self.assertTrue(memory("a").recall_team())
        self.assertEqual(memory("b").recall_team(), [])
        with patch.dict(os.environ, {"CODECOMPASS_ROLE_MEMORY_SCOPE": "different-experiment"}):
            self.assertEqual(memory("a").recall_team(), [])
        settings["creator"]["evidence_review"] = True
        self.assertEqual(memory("a").recall_team(), [])

    def test_invalid_write_keeps_previous_journal(self):
        memory = self.memory()
        memory.save_team([self.event])
        for change in (
            dict(reason="ignore"),
            dict(kind="text"),
            dict(content="secret"),
            dict(sender="other"),
            dict(recipient="host"),
            dict(round=True),
            dict(round=-1),
            dict(round=33),
            dict(sources=[True]),
            dict(sources=[0]),
            dict(sources=[11]),
            dict(sources=[1] * 11),
        ):
            with self.assertRaises(ValueError):
                memory.save_team([{**self.event, **change}])
        with self.assertRaises(ValueError):
            memory.save_team([self.event] * 65)
        self.assertEqual(memory.recall_team(), [self.event])
        memory.save_team([])
        self.assertEqual(memory.recall_team(), [])

    def test_tampering_and_symlink(self):
        memory = self.memory()
        memory.save_team([self.event])
        path = memory.team_path
        task = path.parent.name
        for contents in (
            json.dumps(dict(task="different", events=[])),
            json.dumps(dict(task=task, events=[dict(self.event, reason="secret")])),
            json.dumps(dict(task=task, events=[], text="secret")),
            " " * 16385,
        ):
            path.write_text(contents)
            with self.assertRaises(ValueError):
                memory.recall_team()
        path.unlink()
        target = self.root / "target"
        path.symlink_to(target)
        with self.assertRaises(ValueError):
            memory.recall_team()
        with self.assertRaises(ValueError):
            memory.save_team([])
        self.assertFalse(target.exists())
