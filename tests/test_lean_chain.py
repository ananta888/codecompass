import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from codecompass_slice.evidence import QuerySources
from codecompass_slice.lean_chain import build_chain
from codecompass_slice.lean_context import build_context, prompt_bundle


def chain(text, names):
    with TemporaryDirectory() as root:
        path = Path(root) / "Example.lean"
        path.write_text(text)
        sources = QuerySources(Path(root), {path.name: hashlib.sha256(path.read_bytes()).hexdigest()})
        rows = [dict(id=f"lean:{path.name}:{line}::{name}") for line, name in names]
        return build_chain(build_context(rows, sources), sources)


class ChainTests(unittest.TestCase):
    def test_application_uses_body_not_target_type(self):
        c = chain(
            "def Goal := True\nlemma given : Goal := trivial\nlemma via : Goal := given",
            [(3, "via"), (1, "Goal"), (2, "given")],
        )
        self.assertEqual(c["order"], [3, 1])
        self.assertEqual(c["nodes"][0]["uses"], [3])
        self.assertNotIn("[2]", c["text"])
        self.assertFalse(c["verified"])
        self.assertTrue(c["heuristic"])

    def test_local_and_cross_declaration_chain(self):
        c = chain(
            """lemma alpha : True := trivial
lemma beta (a : True) : True := a
lemma via : True := by
  have h := alpha
  exact beta h""",
            [(3, "via"), (1, "alpha"), (2, "beta")],
        )
        steps = c["nodes"][0]["steps"]
        self.assertEqual(steps[0]["sources"], [2])
        self.assertEqual(steps[1]["sources"], [3])
        self.assertEqual(steps[1]["depends"], [0])
        self.assertIn("have h := alpha → exact beta h", c["text"])
        self.assertEqual(steps[1]["line"], 5)

    def test_ambiguity_and_holes(self):
        c = chain(
            "lemma A.x : True := trivial\nlemma B.x : True := trivial\nlemma via : True := by\n  have t := x\n  sorry",
            [(3, "via"), (1, "A.x"), (2, "B.x")],
        )
        self.assertEqual(c["order"], [1])
        self.assertIn("ambiguous:1:0", c["warnings"])
        self.assertIn("hole:1:1", c["warnings"])

    def test_cycles_and_explicit_names(self):
        c = chain(
            "lemma a : True := B.x\nlemma B.x : True := a\nlemma C.x : True := trivial",
            [(1, "a"), (2, "B.x"), (3, "C.x")],
        )
        self.assertEqual(c["order"], [2, 1])
        self.assertIn("cycle:1", c["warnings"])

    def test_comment_cannot_add_edge(self):
        c = chain(
            "lemma via : True := by\n  -- other\n  trivial\nlemma other : True := trivial", [(1, "via"), (4, "other")]
        )
        self.assertEqual(c["order"], [1])
        self.assertEqual(c["nodes"][0]["comments"][0]["line"], 2)

    def test_bounded_output_and_prompt(self):
        c = chain("lemma via : True := by\n" + "  skip\n" * 105 + "  trivial", [(1, "via")])
        self.assertIn("scan_limit:1", c["warnings"])
        self.assertLessEqual(len(c["text"]), 2600)
        reply = prompt_bundle(
            chain=True,
            reply=dict(
                lean_context=dict(cards=[dict(number=1)], text="old"),
                lean_chain=c,
                question="why?",
                manifest_hash="x",
                warnings=[],
            ),
        )
        self.assertIn(c["text"], reply["messages"][1]["content"])

    def test_application_roles_and_shadow(self):
        c = chain(
            "lemma a : True := f x\nlemma f (t : True) : True := t\nlemma x : True := trivial",
            [(1, "a"), (2, "f"), (3, "x")],
        )
        self.assertEqual(c["nodes"][0]["steps"][0]["application"], dict(function=2, arguments=[3], form="apply"))
        c = chain(
            "lemma via : True := by\n  have hidden := trivial\n  exact hidden\nlemma hidden : True := trivial",
            [(1, "via"), (4, "hidden")],
        )
        self.assertEqual(c["order"], [1])
