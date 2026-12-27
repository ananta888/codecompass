import unittest

from codecompass_slice.lean_steps import extract_steps


def parse(source):
    lines = source.splitlines()
    return extract_steps(lines, 1, len(lines))


class LeanStepTests(unittest.TestCase):
    def test_direct_and_default_argument(self):
        rows = parse("theorem via (n : Nat := 42) : P n :=\n  base n\nlemma unrelated : P 0 := other")
        self.assertEqual(rows, [dict(line=2, end=2, text="base n", kind="term", binds=[], depends=[])])

    def test_comments_shadowing_and_projections(self):
        rows = parse("""lemma via : True := by
  have h := base
  /- have h := bogus /- nested -/ -/
  have h := h.symm
  have k := other.h -- h
  exact final h k
""")
        self.assertEqual([x["depends"] for x in rows], [[], [0], [], [1, 2]])
        self.assertEqual(rows[1]["line"], 4)

    def test_nested_have_and_scope_exit(self):
        rows = parse("""theorem foo : P := by
  have h := base
  have h : Q := by
    have tmp := f h
    exact tmp
  have k : Q := by
    exact h
  exact g h k
""")
        self.assertEqual([x["depends"] for x in rows], [[], [], [0], [2], [], [1], [1, 4]])

    def test_branches_and_holes(self):
        rows = parse("""lemma both : P ∧ Q := by
  constructor
  · have h := a
    exact h
  · exact h
""")
        self.assertEqual(rows[-2]["depends"], [1])
        self.assertEqual(rows[-1]["depends"], [])
        self.assertEqual(parse("theorem missing : P := by sorry")[0]["kind"], "hole")

    def test_multiline_rewrite_and_inline_steps(self):
        rows = parse("""lemma test : P := by
  obtain ⟨x, _, h⟩ := first
  rw [h,
    foo x]; apply final
""")
        self.assertEqual(rows[0]["binds"], ["x", "h"])
        self.assertEqual(rows[1]["depends"], [0])
        self.assertEqual((rows[1]["line"], rows[1]["end"]), (3, 4))
        self.assertEqual([x["kind"] for x in rows], ["obtain", "rewrite", "apply"])

    def test_no_proof(self):
        self.assertEqual(parse("axiom a : Nat"), [])
        self.assertEqual(parse("theorem t : True"), [])
        self.assertEqual(extract_steps(["theorem x : P := y"], 0, 1), [])

    def test_intro_and_named_argument(self):
        rows = parse("lemma t : P := by\n  intro x\n  exact f (x := y)")
        self.assertEqual(rows[1]["depends"], [])
