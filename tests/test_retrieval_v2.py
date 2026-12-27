import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from codecompass_slice.indexer import RepositoryIndexer
from codecompass_slice.python_symbols import build_python_symbol_index
from codecompass_slice.query_service import SliceQueryService


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "repo"
        self.root.mkdir()
        self.args = {"repo_root": self.root, "index_path": Path(tmp.name) / "graph.json"}
        self.indexer = RepositoryIndexer(**self.args)
        self.service = SliceQueryService(**self.args)

    def test_digest_and_rebuild(self):
        f = self.root / "numbers.py"
        f.write_text("def invoice_total(): return 42\n")
        self.indexer.index()
        result = self.service.query("invoice_total")
        self.assertIn("42", result["results"][0]["snippets"][0]["text"])
        f.write_text("def invoice_total(): return 17\n")
        stale = self.service.query("invoice_total")
        self.assertEqual(stale["results"], [])
        self.assertIn("source_changed_reindex", stale["warnings"])
        self.indexer.index()
        fresh = self.service.query("invoice_total")
        self.assertNotEqual(fresh["manifest_hash"], result["manifest_hash"])
        self.assertIn("17", fresh["results"][0]["snippets"][0]["text"])

    def test_lean_replaced(self):
        path = self.root / "Example.lean"
        path.write_text("theorem exampleTarget : True := trivial")
        self.indexer.index()
        path.write_text("theorem bogus : False := sorry")
        row = self.service.query("exampleTarget")
        self.assertEqual(row["lean_evidence"], [])
        self.assertEqual(row["stale_sources"], ["Example.lean"])

    def test_exact_before_truncation(self):
        for i in range(70):
            (self.root / f"a{i}.py").write_text(f"class Item{i}:\n    def run(self): pass\n")
        (self.root / "z.py").write_text("class PaymentWorker:\n    def run(self): pass\n")
        self.indexer.index()
        row = self.service.query("PaymentWorker.run", limit=1)
        self.assertEqual(row["results"][0]["path"], "z.py")
        self.assertTrue(row["results"][0]["matched_ids"][0].endswith("::PaymentWorker.run"))
        self.assertLessEqual(row["diagnostics"]["files_read"], 40)

    def test_duplicate_symbol(self):
        for name in ("alpha", "beta"):
            (self.root / f"{name}.py").write_text("def settle_invoice(): pass")
        self.indexer.index()
        self.assertIn("settle_invoice", self.service.query("settle_invoice")["ambiguous_symbols"])
        self.assertIn("no_matching_evidence", self.service.query("unknown_invoice_ghost")["warnings"])

    def test_nested_function_scope(self):
        modules = build_python_symbol_index(
            {"one.py": "def outer():\n    def check(): pass\n    check()\n", "two.py": "def caller(): check()\n"}
        )
        calls = modules.call_edges_by_file
        self.assertEqual(len(calls["one.py"]), 1)
        self.assertFalse(calls.get("two.py"))
        self.assertIn("outer.<locals>.check", str(calls["one.py"]))

    def test_verified_path_only(self):
        (self.root / "notes.md").write_text("Just a document.")
        self.indexer.index()
        row = self.service.query("notes.md")["results"][0]
        self.assertEqual(row["snippets"][0]["kind"], "file_header")
        self.assertEqual(row["source_sha256"], row["snippets"][0]["sha256"])
