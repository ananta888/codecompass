"""Offline regression and scope tests for lexical controls."""

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from codecompass_slice.lean_claims import Claim, Snapshot, check, citations, map_citations, resolve


class LeanClaimsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.file = self.root / "Test.lean"
        self.raw = (
            "-- αβ\r\n"
            "theorem Local.alias : True := /- nested /- theorem f -/ -/ realTerm -- wrong\r\n"
            "lemma long_bound : 1 ≤ 2 := by\r\n" + "  -- " + "β" * 1500 + "\r\n" + "\r\n" * 42 + "  exact end_term\r\n"
            "/-- docs -/\r\n"
            "def next : Nat := 7\r\n"
        ).encode()
        self.file.write_bytes(self.raw)
        self.snapshot = Snapshot(self.root, "fixture", "a" * 40)
        self.key = "lean:Test.lean:2::Local.alias"
        self.long = "lean:Test.lean:3::long_bound"
        self.alias = self.snapshot.read(self.key)
        self.span = self.alias.span
        self.visible = {self.span.id: self.span}
        self.probe = Claim("a", "direct_alias", "realTerm", self.span.id)

    def test_explicit_name_and_ambiguity(self):
        inventory = [self.key, self.long, "lean:Else.lean:1::Other.alias", "lean:A.lean:1::of"]
        self.assertEqual(resolve("Explain Local.alias", inventory)["key"], self.key)
        self.assertEqual(resolve("alias", inventory)["status"], "ambiguous")
        self.assertEqual(resolve("Explain the proof of long_bound", inventory)["key"], self.long)
        self.assertEqual(resolve("Erkläre die Ungleichung", inventory)["status"], "missing")
        self.assertEqual(resolve("Explain `alias`", inventory)["status"], "ambiguous")
        self.assertIsNone(resolve("Explain long_bound and `alias`", inventory)["key"])

    def test_reload_and_byte_offsets(self):
        clipped = self.snapshot.read(self.long, budget=63)
        self.assertTrue(clipped.span.truncated)
        self.assertIsNone(self.snapshot.verify(clipped.span))
        self.assertEqual(clipped.facts(), {})
        with self.assertRaises(ValueError):
            self.snapshot.reload(clipped, max_bytes=70)
        full = self.snapshot.reload(clipped)
        self.assertEqual(full, self.snapshot.read(self.long))
        self.assertGreater(full.span.line_end, 40)
        self.assertEqual(full.facts()["proof_term"], "by exact end_term")
        self.assertNotIn("def next", full.text)
        for obj in [self.alias, clipped, full]:
            self.assertEqual(self.raw[obj.span.start : obj.span.end], obj.text.encode())
        self.assertIn("\r\n", self.alias.text)

    def test_reload_changed_tail(self):
        clipped = self.snapshot.read(self.long, budget=63)
        self.file.write_bytes(self.raw.replace(b"end_term", b"changed_term"))
        with self.assertRaises(ValueError):
            self.snapshot.reload(clipped)

    def test_stale_moved_and_forged(self):
        self.assertEqual(self.snapshot.verify(self.span), self.alias)
        self.assertIsNone(self.snapshot.verify(replace(self.span, start=self.span.start + 1)))
        self.assertIsNone(self.snapshot.verify(replace(self.span, repository="different")))
        self.assertIsNone(self.snapshot.verify(replace(self.span, revision="b" * 40)))
        self.file.write_bytes(self.raw + b"-- elsewhere")
        self.assertIsNone(self.snapshot.verify(self.span))
        self.file.unlink()
        self.assertIsNone(self.snapshot.verify(self.span))

    def test_unauthorized_paths_and_budget(self):
        (self.root / "Link.lean").symlink_to(self.file)
        for path in ["Link.lean", "../Test.lean", "/Test.lean", "Test.lean/../Test.lean", "unknown.lean"]:
            with self.assertRaises(ValueError):
                self.snapshot.read(self.key.replace("Test.lean", path))
        for cost in [-1, 0, False, 64001]:
            with self.assertRaises(ValueError):
                self.snapshot.read(self.key, budget=cost)
        with self.assertRaises(ValueError):
            self.snapshot.read(self.key.replace("Local.alias", "Other"))

    def test_citation_groups(self):
        labels = {1: "a", 2: "b", 3: "c"}
        self.assertEqual(citations("Quelle [1, 2, 3]", labels), citations("[1] [2] [3]", labels))
        self.assertEqual(map_citations("[2, 1]", labels, {5: "a", 7: "b"}), (7, 5))
        for bad in ["[1, 4]", "[3][a]", "[1,", "[1] ]", "", "[01]", "[0]", "[1,,2]"]:
            with self.assertRaises(ValueError):
                citations(bad, labels)
        for invalid in [{1: "b"}, {1: "a", 2: "a"}]:
            with self.assertRaises(ValueError):
                map_citations("[1]", labels, invalid)

    def test_true_false_unknown(self):
        for text, visible, expected in [
            ("realTerm", self.visible, "supported"),
            ("wrong", self.visible, "contradicted"),
            ("realTerm", {}, "insufficient_evidence"),
            ("realTerm", {self.span.id: replace(self.span, sha256="0" * 64)}, "insufficient_evidence"),
        ]:
            result = check(self.snapshot, [replace(self.probe, expected=text)], visible)["a"]
            self.assertEqual(result["verdict"], expected)
            self.assertFalse(result["answer_verified"])

    def test_unresolved_premise(self):
        negative = replace(self.probe, expected="unrelated")
        dependent = replace(self.probe, id="b", premises=("a",))
        result = check(self.snapshot, [negative, dependent], self.visible)["b"]
        self.assertEqual(result["verdict"], "insufficient_evidence")
        self.assertEqual(result["unresolved"], ["a"])

    def test_reject_invalid_graph_and_operation(self):
        for steps in [
            [],
            [self.probe] * 65,
            [self.probe] * 2,
            [replace(self.probe, rule="exec")],
            [replace(self.probe, expected="x" * 4100)],
            [replace(self.probe, premises=("a",))],
            [replace(self.probe, premises=("missing",))],
            [replace(self.probe, id=str(n), premises=(str(n - 1),) if n else ()) for n in range(11)],
        ]:
            with self.assertRaises(ValueError):
                check(self.snapshot, steps, self.visible)
