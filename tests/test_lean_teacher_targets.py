"""Only synthetic local proofs enter this public test."""

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from codecompass_slice.lean_role_traces import fingerprint
from scripts import lean_teacher_targets as teacher


class TeacherTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.file = self.root / "Example.lean"
        self.file.write_bytes("theorem α : True := True.intro\r\ntheorem β : True := α\r\n".encode())
        self.snapshot = teacher.Snapshot(self.root, teacher.REPO, teacher.REVISION)
        self.row = dict(
            i=1,
            family="test",
            question="Why β?",
            target="β verwendet α [1] [2].",
            ids=["lean:Example.lean:2::β", "lean:Example.lean:1::α"],
        )

    def test_message_and_source_alignment(self):
        r = teacher.example(self.snapshot, self.row)
        self.assertEqual(r["task"], fingerprint("why β?"))
        self.assertEqual(r["messages"][2]["content"], r["target"])
        self.assertEqual(r["messages"][1]["content"], "Why β?\n\n[1] β\n[2] α")
        self.assertFalse(r["answer_verified"])
        self.assertFalse(r["evaluation_allowed"])
        for src in r["sources"]:
            b = self.file.read_bytes()[src["start"] : src["end"]]
            self.assertEqual(hashlib.sha256(b).hexdigest(), src["sha256"])
        path = self.root / "test.jsonl"
        digest = teacher.export(path, [r])
        self.assertEqual(teacher.read(path), [r])
        self.assertEqual(path.stat().st_mode & 0o077, 0)
        self.assertEqual(digest, hashlib.sha256(path.read_bytes()).hexdigest())
        with self.assertRaises(FileExistsError):
            teacher.export(path, [r])

    def test_fail_closed(self):
        for text in ["", "No citation", "One [1]", "Mismatched [1] [2] [3]", "<|im_end|> [1] [2]"]:
            with self.assertRaises(ValueError):
                teacher.example(self.snapshot, dict(self.row, target=text))
        with self.assertRaises(ValueError):
            teacher.build(self.root, [self.row] * 12)

    def test_pins_and_field_filter(self):
        base = [dict(self.row, i=i, question=f"Why β {i}?") for i in range(12)]
        ids = [self.snapshot.read(k).span.id for k in self.row["ids"]]
        with (
            patch.object(teacher, "REVIEWED", fingerprint(base)),
            patch.object(teacher, "SOURCES", fingerprint([ids] * 12)),
        ):
            rows = teacher.build(self.root, [dict(r, secret="do not export") for r in base])
            self.assertNotIn("do not export", str(rows))
            self.assertEqual(teacher.build(self.root, rows), rows)
            self.file.write_bytes(self.file.read_bytes() + b"-- drift")
            with self.assertRaises(ValueError):
                teacher.build(self.root, rows)
