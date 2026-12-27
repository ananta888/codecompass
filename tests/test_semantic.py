"""Public query path, offline fallback, optional real CPU embeddings."""

import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from codecompass_slice.embeddings import MiniLM
from codecompass_slice.indexer import RepositoryIndexer
from codecompass_slice.query_service import SliceQueryService


class SemanticTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "src"
        self.root.mkdir()
        self.args = dict(repo_root=self.root, index_path=self.root.parent / "index.json")
        self.target = self.root / "A.lean"
        self.target.write_text("theorem zetaZeros : True := trivial\ntheorem zetaBound : True := zetaZeros\n")
        (self.root / "B.lean").write_text("theorem unrelated : True := trivial\n")
        self.indexer = RepositoryIndexer(**self.args)
        self.indexer.index()

    @patch.dict(os.environ, CODECOMPASS_MODEL_DIR="off")
    def test_translation_reaches_files_and_verified_evidence(self):
        service = SliceQueryService(**self.args)
        for q in ["Nullstellen der Zetafunktion", "Les zéros de la fonction zêta", "ceros de la función zeta"]:
            answer = service.query(q, limit=2)
            self.assertEqual(answer["results"][0]["path"], "A.lean")
            self.assertIn("math/number_theory", answer["semantic"]["domains"])
            self.assertTrue(answer["lean_evidence"][0]["id"].endswith("::zetaZeros"))
            self.assertTrue(answer["lean_evidence"][0]["heuristic"])
        self.target.write_text("theorem other : True := trivial\n")
        result = service.query("Nullstellen der Zetafunktion")
        self.assertIn("source_changed_reindex", result["warnings"])
        self.assertFalse(result["lean_evidence"])
        self.assertFalse(result["semantic"]["hits"])
        self.indexer.index()
        self.assertFalse(service.query("Nullstellen der Zetafunktion")["lean_evidence"])

    def test_model_failure_visible_and_named_path_independent(self):
        (self.root / "model.onnx").write_bytes(b"broken")
        with patch.dict(os.environ, CODECOMPASS_MODEL_DIR=str(self.root)):
            svc = SliceQueryService(**self.args)
            answer = svc.query("Nullstellen der Zetafunktion")
            self.assertIn("embedding_model_unavailable:ValueError", answer["warnings"])
            self.assertTrue(answer["lean_evidence"])
            named = svc.query("zetaBound")
            self.assertFalse(named["lean_evidence"][0]["heuristic"])
            self.assertTrue(named["semantic"]["explicit"])

    @unittest.skipUnless(os.getenv("CODECOMPASS_MODEL_DIR") not in (None, "", "off"), "pinned MiniLM required")
    def test_encoder_incremental_and_corruption(self):
        m = MiniLM(os.environ["CODECOMPASS_MODEL_DIR"])
        cache = self.root.parent / "vec.db"
        rows = {"one": {"symbol": "primeNumber"}, "two": {"symbol": "realPart"}}
        m.index(rows, cache)
        before = m.matrix.copy()
        self.assertEqual(before.shape, (2, 384))
        self.assertEqual(m.encoded, 2)
        m.index(rows, cache)
        self.assertEqual(m.reused, 2)
        db = sqlite3.connect(cache)
        db.execute("UPDATE embeddings SET vec=x'00' WHERE key=(SELECT min(key) FROM embeddings)")
        db.commit()
        db.close()
        m.index(rows, cache)
        self.assertEqual(m.encoded, 1)
        self.assertTrue((before == m.matrix).all())
        answer = SliceQueryService(**self.args).query("Nullstellen der Zetafunktion")
        self.assertTrue(answer["semantic"]["model"])
        self.assertFalse(answer["warnings"])
