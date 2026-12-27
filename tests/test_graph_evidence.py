"""Semantic fallback must cite verified Lean passages, including intermediate steps."""
import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from ananta_codecompass.graph_store import CodeCompassGraphStore
from codecompass_slice.evidence import QuerySources
from codecompass_slice.graph_evidence import expand_evidence
from codecompass_slice.indexer import RepositoryIndexer
from codecompass_slice.lean_evidence import evidence


def hit(key, score=1.0):
    return {"id": key, "score": score, "domains": ["analysis"], "concepts": ["bound"]}


BASE = "lean:Base.lean:1::baseClaim"
SHARED = "lean:Bridge.lean:2::sharedClaim"
A = "lean:Main.lean:2::firstGoal"
B = "lean:Main.lean:3::secondGoal"
USE = "lean:Use.lean:2::finalGoal"


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "src"
        self.root.mkdir()
        files = {
            "Base.lean": "lemma baseClaim : True := trivial",
            "Bridge.lean": "import Base\nlemma sharedClaim : True := baseClaim",
            "Main.lean": "import Bridge\ntheorem firstGoal : True := sharedClaim\n"
                         "theorem secondGoal : True := sharedClaim",
            "Use.lean": "import Main\ntheorem finalGoal : True := firstGoal",
        }
        self.digests = {}
        for file, text in files.items():
            (self.root / file).write_bytes(text.encode())
            self.digests[file] = hashlib.sha256(text.encode()).hexdigest()
        index = Path(temp.name) / "graph.json"
        RepositoryIndexer(repo_root=self.root, index_path=index).index()
        self.store = CodeCompassGraphStore(index_path=index)

    def test_multiple_seeds_and_reverse_use(self):
        hits = [hit(A), hit(B, 0.75), hit(B)]
        rows = expand_evidence(self.root, self.store, hits)
        self.assertEqual([x["id"] for x in rows], [A, B, SHARED, USE, BASE])
        self.assertEqual(rows[1]["score"], 0.75)
        self.assertEqual(rows[2]["reason"], "shared_reference")
        self.assertEqual(rows[2]["seed_ids"], [A, B])
        self.assertEqual(rows[3]["reason"], "referenced_by")
        self.assertEqual(rows[4]["depth"], 2)
        self.assertEqual(rows[4]["via"], SHARED)
        self.assertNotIn("secondGoal", rows[0]["text"])
        self.assertEqual(rows[0]["line_end"], 2)
        for row in rows:
            self.assertTrue(row["heuristic"])
            self.assertEqual(row["sha256"], self.digests[row["file"]])
        self.assertEqual(rows, expand_evidence(self.root, self.store, hits))

    def test_legacy_exact_seed(self):
        rows = evidence(self.root, self.store, "firstGoal", sources=QuerySources(self.root, self.digests))
        self.assertEqual(rows[0]["id"], A)
        self.assertFalse(rows[0]["heuristic"])
        self.assertEqual(evidence(self.root, self.store, "what about bounds?"), [])
        self.assertEqual(expand_evidence(self.root, self.store, [hit(A)], 1)[0]["reason"], "semantic_seed")

    def test_stale_intermediate_stops_path(self):
        (self.root / "Bridge.lean").write_text("lemma wrong : True := trivial")
        sources = QuerySources(self.root, self.digests)
        rows = expand_evidence(self.root, self.store, [hit(A)], sources=sources)
        self.assertEqual([r["id"] for r in rows], [A, USE])
        self.assertEqual(sources.stale, {"Bridge.lean"})
        (self.root / "Main.lean").unlink()
        self.assertEqual(expand_evidence(self.root, self.store, [hit(A), hit(B)]), [])

    def test_unverified_and_foreign_digests(self):
        sources = QuerySources(self.root, {})
        self.assertEqual(expand_evidence(self.root, self.store, [hit(A)], sources=sources), [])
        self.assertEqual(sources.unverified, {"Main.lean"})
        altered = b"lemma other : True := trivial\nlemma stale : True := trivial"
        (self.root / "Main.lean").write_bytes(altered)
        other = QuerySources(self.root, {"Main.lean": hashlib.sha256(altered).hexdigest()})
        self.assertEqual(expand_evidence(self.root, self.store, [hit(A)], sources=other), [])

    def test_bounds_and_empty(self):
        with patch.object(self.store, "load", side_effect=AssertionError):
            self.assertEqual(expand_evidence(self.root, self.store, []), [])
            self.assertEqual(expand_evidence(self.root, self.store, [hit(A)], 0), [])
        self.assertEqual(expand_evidence(self.root, self.store, [hit("bogus"), hit(A, float("nan"))]), [])
        rows = expand_evidence(self.root, self.store, [hit(A), hit(B)], 3)
        self.assertEqual([row["id"] for row in rows], [A, B, SHARED])
        with patch.object(self.store, "outgoing_edges", return_value=[]), \
                patch.object(self.store, "incoming_edges", return_value=[]):
            rows = expand_evidence(self.root, self.store, [hit(A), hit(B), hit(BASE)], 3)
            self.assertEqual([row["id"] for row in rows], [A, B, BASE])
