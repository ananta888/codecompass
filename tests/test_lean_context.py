import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from codecompass_slice.evidence import QuerySources
from codecompass_slice.indexer import RepositoryIndexer
from codecompass_slice.lean_context import build_context
from codecompass_slice.query_service import SliceQueryService


class LeanContextTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.file = self.root / "Model.lean"

    def cards(self, source, targets, limit=620):
        self.file.write_text(source)
        reader = QuerySources(self.root, {"Model.lean": hashlib.sha256(self.file.read_bytes()).hexdigest()})
        evidence = [dict(id=f"lean:Model.lean:{i}::{s}") for i, s in targets]
        return build_context(evidence, reader, per_source=limit)["cards"]

    def test_adjacent_documentation_and_different_name_lengths(self):
        rows = self.cards(
            """/-- A meaning. -/
theorem longProofAlias : True := short
/-- Not part of first proof. -/
lemma short : True := trivial
""",
            [(2, "longProofAlias"), (4, "short")],
        )
        self.assertIn("Aussage: True", rows[0]["text"])
        self.assertIn("Direkte Wiederverwendung", rows[0]["text"])
        self.assertNotIn("Not part", rows[0]["text"])
        self.assertEqual(rows[1]["doc_lines"], [3, 3])
        self.assertEqual(rows[0]["references"], [dict(line=2, number=2)])
        self.assertEqual(rows[0]["line_end"], 2)

    def test_long_proof_links_beyond_prefix(self):
        rows = self.cards(
            "lemma x : True := by\n" + "  skip\n" * 105 + "  exact helper\nlemma helper : True := trivial\n",
            [(1, "x"), (108, "helper")],
            220,
        )
        self.assertEqual(rows[0]["references"], [dict(line=107, number=2)])
        self.assertLessEqual(len(rows[0]["text"]), 220)
        self.assertTrue(rows[0]["truncated"])

    def test_lambda_and_named_parameter(self):
        source = "theorem special (a : Nat := 1) : True → True := fun h _ ↦ general h"
        card = self.cards(source, [(1, "special")])[0]
        self.assertIn("Spezialisierung", card["text"])
        self.assertIn("(a : Nat := 1)", card["text"])

    def test_does_not_infer_from_comments(self):
        r = self.cards(
            "lemma alpha : True := by\n  /- linarith /- nested -/ beta -/ trivial\nlemma beta : True := trivial",
            [(1, "alpha"), (3, "beta")],
        )
        self.assertNotIn("Lineare", r[0]["text"])
        self.assertFalse(r[0]["references"])

    def test_service_stale_and_fresh(self):
        self.file.write_text("lemma originalName : True := trivial\ntheorem aliasName : True := originalName")
        args = dict(repo_root=self.root, index_path=self.root / "out.json")
        RepositoryIndexer(**args).index()
        service = SliceQueryService(**args)
        answer = service.query("aliasName")
        self.assertEqual(answer["lean_context"]["cards"][0]["id"], answer["lean_evidence"][0]["id"])
        self.assertIn("[2]", answer["lean_context"]["text"])
        self.file.write_text("theorem aliasName : False := sorry")
        self.assertFalse(service.query("aliasName")["lean_context"])

    def test_cli_mcp_same_prompt_and_stale_refusal(self):
        from codecompass_mcp.server import _tool_query
        from codecompass_slice.cli import _dispatch, build_parser

        self.file.write_text("lemma originalName : True := trivial")
        index = self.root / "out.json"
        RepositoryIndexer(repo_root=self.root, index_path=index).index()
        args = build_parser().parse_args(
            [
                "query",
                "--repo",
                str(self.root),
                "--index",
                str(index),
                "--question",
                "originalName",
                "--lean-prompt",
            ]
        )
        result = _dispatch(args)
        self.assertEqual(
            result,
            _tool_query(
                dict(
                    repo_path=str(self.root),
                    index_path=str(index),
                    question="originalName",
                    lean_prompt=True,
                )
            ),
        )
        self.assertIn("[1]", result["messages"][1]["content"])
        self.assertEqual(result["citations"][0]["number"], 1)
        self.file.write_text("lemma originalName : False := sorry")
        self.assertEqual(_dispatch(args)["messages"], [])

    def test_no_prompt_on_ambiguity_or_missing_context(self):
        from codecompass_slice.lean_context import prompt_bundle

        for data in [{}, {"lean_context": {"cards": [{}]}, "warnings": ["ambiguous_symbol"]}]:
            reply = prompt_bundle({"warnings": [], "manifest_hash": "", **data})
            self.assertFalse(reply["messages"])
            self.assertIn("lean_prompt_unavailable", reply["warnings"])

    def test_chain_opt_in_cli_mcp(self):
        from codecompass_mcp.server import _tool_query
        from codecompass_slice.cli import _dispatch, build_parser

        self.file.write_text("lemma originalName : True := trivial\ntheorem aliasName : True := originalName")
        index = self.root / "out.json"
        RepositoryIndexer(repo_root=self.root, index_path=index).index()
        args = build_parser().parse_args(
            [
                "query",
                "--repo",
                str(self.root),
                "--index",
                str(index),
                "--question",
                "aliasName",
                "--lean-chain",
            ]
        )
        result = _dispatch(args)
        self.assertEqual(
            result,
            _tool_query(
                dict(
                    repo_path=str(self.root),
                    index_path=str(index),
                    question="aliasName",
                    lean_chain=True,
                )
            ),
        )
        self.assertEqual(result["mode"], "chain")
        self.assertIn("[2] → [1]", result["messages"][1]["content"])
