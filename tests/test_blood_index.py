"""Integration checks for syntax evidence and incremental linking."""

import json
import sys
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from codecompass_slice.indexer import RepositoryIndexer
from codecompass_slice.quality import assess
from codecompass_slice.query_service import SliceQueryService

GRAMMAR = find_spec("codecompass_blood_grammar") and find_spec("tree_sitter")


class BloodIndexTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.file = self.root / "caller.blood"
        self.index = self.root / "index.json"
        self.worker = RepositoryIndexer(repo_root=self.root, index_path=self.index)

    def test_missing_grammar_reports_error_and_no_symbols(self) -> None:
        self.file.write_text("namespace app\npub fn f(x: i64) -> i64 { x }")
        with patch.dict(sys.modules, {"codecompass_blood_grammar": None}):
            summary = self.worker.index().summary
        self.assertFalse(summary["quality"]["passed"])
        self.assertEqual(summary["parse_errors"], ["caller.blood:parser_unavailable:blood"])
        self.assertEqual(summary["blood_symbol_count"], 0)

    @unittest.skipUnless(GRAMMAR, "requires pinned Blood grammar")
    def test_utf8_contracts_effects_and_calls_are_source_linked(self) -> None:
        data = (
            "// größe and fake()\r\nnamespace app\r\n"
            "pub fn caller(x: i64) -> i64 needs { std.Fs, Clock } fails { Broken }\r\n"
            "requires x > 0 ensures { r => r >= x } { other.apply(x) }\r\n"
            'const NOTE: str = "fake()"\r\n'
            "namespace other\r\npub fn apply(x: i64) -> i64 { x }\r\n"
        ).encode()
        self.file.write_bytes(data)
        summary = self.worker.index().summary
        self.assertEqual(summary["parse_errors"], [])
        self.assertEqual(summary["blood_symbol_count"], 3)
        self.assertEqual(summary["call_edge_count"], 1)
        self.assertEqual(summary["unresolved_call_sites"], 0)
        graph = json.loads(self.index.read_bytes())
        symbol = next(n for n in graph["semantic_nodes"] if n["symbol"] == "caller")
        self.assertEqual(symbol["provenance"]["line_start"], 3)
        self.assertEqual(symbol["attributes"]["qualified_name"], "app.caller")
        self.assertEqual(symbol["attributes"]["declared_needs"], ["std.Fs", "Clock"])
        self.assertEqual(symbol["attributes"]["declared_fails"], ["Broken"])
        facts = symbol["attributes"]["clauses"]
        self.assertEqual([f["kind"] for f in facts], ["needs", "fails", "requires", "ensures"])
        for fact in facts:
            span = fact["span"]
            self.assertEqual(data[span["byte_start"] : span["byte_end"]].decode(), fact["text"])
        (edge,) = graph["semantic_edges"]
        self.assertTrue(edge["target_id"].endswith("::other.apply"))
        span = edge["provenance"]
        self.assertEqual(data[span["byte_start"] : span["byte_end"]], b"other.apply(x)")
        self.assertTrue(assess(self.root, self.index)["passed"])
        service = SliceQueryService(repo_root=self.root, index_path=self.index)
        self.assertEqual(service.query("caller")["results"][0]["path"], "caller.blood")

    @unittest.skipUnless(GRAMMAR, "requires pinned Blood grammar")
    def test_relink_on_ambiguity_deletion_and_syntax_error(self) -> None:
        self.file.write_text("namespace app\npub fn twice(x: i64) -> i64 { inc(inc(x)) }")
        target = self.root / "target.blood"
        target.write_text("namespace app\npub fn inc(x: i64) -> i64 { x + 1 }")
        self.assertEqual(self.worker.index().summary["call_edge_count"], 2)
        with patch("codecompass_slice.indexer._parse", side_effect=AssertionError):
            self.assertEqual(self.worker.index().summary["incremental"]["reused"], 2)
        duplicate = self.root / "ambiguous.blood"
        duplicate.write_bytes(target.read_bytes())
        summary = self.worker.index().summary
        self.assertEqual(summary["incremental"]["parsed"], 1)
        self.assertEqual(summary["unresolved_call_sites"], 2)
        self.assertEqual(summary["call_edge_count"], 0)
        duplicate.unlink()
        self.assertEqual(self.worker.index().summary["call_edge_count"], 2)
        before = self.index.read_bytes()
        self.worker.index(incremental=False)
        self.assertEqual(before, self.index.read_bytes())
        target.write_text("namespace app\nfn inc(")
        summary = self.worker.index().summary
        self.assertEqual(summary["incremental"]["reused"], 1)
        self.assertFalse(summary["quality"]["passed"])
        self.assertEqual(summary["call_edge_count"], 0)
        self.assertEqual(summary["blood_symbol_count"], 1)
