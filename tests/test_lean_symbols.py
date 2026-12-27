"""Regression cases for the static Lean adapter."""

import tempfile
import unittest
from pathlib import Path

from codecompass_slice.indexer import RepositoryIndexer
from codecompass_slice.lean_symbols import lean_records
from codecompass_slice.query_service import SliceQueryService


class LeanTests(unittest.TestCase):
    def test_imports_and_visibility(self):
        sources = {
            "src/A.lean": "theorem A.foo : True := trivial",
            "src/B.lean": "public import A",
            "src/C.lean": "import B\nlemma result : True := A.foo",
            "Other.lean": "lemma unrelated : True := A.foo",
        }
        records = lean_records(sources)
        self.assertEqual(records, lean_records(dict(reversed(list(sources.items())))))
        refs = [r for r in records if r.get("type") == "references"]
        self.assertEqual(len(refs), 1)
        self.assertTrue(refs[0]["heuristic"])
        self.assertEqual(refs[0]["target"], "lean:src/A.lean:1::A.foo")
        self.assertEqual(refs[0]["source"], "lean:src/C.lean:2::result")

    def test_cycles_and_ambiguous_names(self):
        rows = lean_records({
            "A.lean": "import B\nlemma A.shared : True := trivial",
            "B.lean": "import A\nlemma B.shared : True := trivial",
            "C.lean": "import A\nlemma result : True := shared",
        })
        self.assertFalse(any(row.get("type") == "references" for row in rows))

    def test_comment_and_string_exclusion(self):
        rows = lean_records({"A.lean": """
/- /- nested -/
lemma hidden : True := trivial -/
def firstName := 1
def secondName := "firstName /-" -- firstName
@[simp] lemma valid : True := trivial
"""})
        self.assertEqual([r["name"] for r in rows if "name" in r],
                         ["firstName", "secondName", "valid"])
        self.assertFalse(any(r.get("type") == "references" for r in rows))

    def test_query_in_mixed_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "src"
            root.mkdir()
            (root / "Main.lean").write_text("-- demo\nlemma demoResult : True := trivial\n")
            (root / "sample.py").write_text("def hello(): pass")
            (root / ".lake").mkdir()
            (root / ".lake" / "Cached.lean").write_text("def ignored := 0")
            index = Path(tmp) / "index.json"
            result = RepositoryIndexer(repo_root=root, index_path=index).index()
            self.assertEqual(result.summary["lean_module_count"], 1)
            self.assertEqual(result.summary["symbol_count"], 2)
            query = SliceQueryService(repo_root=root, index_path=index).query("demoResult")
            hit = query["results"][0]
            self.assertEqual(hit["path"], "Main.lean")
            self.assertIn("demoResult", hit["symbols"])
            self.assertIn("demoResult", str(hit["snippets"]))
