import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from codecompass_slice.indexer import RepositoryIndexer
from codecompass_slice.lean_role_context import RLM_REVISION, role_context, verification_session
from codecompass_slice.query_service import SliceQueryService


class RoleContextTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "Example.lean").write_text("""lemma baseFact : True := by trivial
lemma helperFact : True := baseFact
lemma topClaim : True := by
  exact helperFact
""")
        args = dict(repo_root=root, index_path=root / "index.json")
        RepositoryIndexer(**args).index()
        self.reply = SliceQueryService(**args).query("topClaim", limit=5)
        p = patch("codecompass_slice.lean_certificate.certify", return_value={"status": "verified"})
        self.cert = p.start()
        self.addCleanup(p.stop)
        self.ask = Mock(side_effect=lambda messages, choices, **kwargs: choices[-1])

    def bundle(self, role="creator", **settings):
        config = dict(ncm="native", rlm="native", budget=5, depth=2)
        config.update(settings)
        return role_context(self.reply, role, config, self.ask)

    def test_flat_sources_without_inference(self):
        result = self.bundle("verifier", ncm="off", rlm="off", budget=2)
        self.assertIn("exact helperFact", result["context"])
        self.assertEqual(result["levels"], [])
        self.assertEqual(result["trace"], [])
        self.assertEqual([c["number"] for c in result["citations"]], [1, 2])
        self.assertFalse(result["answer_verified"])
        self.ask.assert_not_called()

    def test_different_roles_and_bounds(self):
        self.assertEqual(len(self.bundle()["visited"]), 3)
        self.assertEqual(len(self.bundle(depth=1)["visited"]), 2)
        self.assertEqual(len(self.bundle(budget=1)["visited"]), 1)
        self.assertEqual(len(self.bundle(ncm="off")["visited"]), 3)
        self.assertNotEqual(self.bundle("planner")["context"], self.bundle("critic")["context"])
        self.ask.side_effect = lambda *a, **k: "__import__('os')"
        with self.assertRaises(RuntimeError):
            self.bundle()

    def test_graph_cache_is_question_local_and_tamper_sensitive(self):
        self.cert.side_effect = lambda _: {"status": "verified"}
        with verification_session():
            first = self.bundle()
            first["verification"]["status"] = "tampered"
            self.assertEqual(self.bundle("critic")["verification"]["status"], "verified")
            self.cert.assert_called_once()
            self.reply["lean_chain"]["nodes"][0]["body"] = "other"
            self.bundle()
            self.assertEqual(self.cert.call_count, 2)
        self.bundle()
        self.assertEqual(self.cert.call_count, 3)

    def test_failure_blocks_before_retrieval(self):
        self.cert.return_value = {"status": "rejected"}
        with patch("codecompass_slice.lean_ncm.plans") as codec, self.assertRaises(RuntimeError):
            self.bundle(ncm="original")
        codec.assert_not_called()
        self.ask.assert_not_called()

    def test_explicit_and_adaptive_rlm(self):
        with (
            patch.dict(os.environ, {"CODECOMPASS_RLM_ORIGINAL": "1"}),
            patch("codecompass_slice.lean_role_context._upstream", side_effect=RuntimeError("not installed")),
        ):
            self.assertEqual(self.bundle(rlm="auto")["rlm"]["reason"], "adapter_unavailable")
            self.assertEqual(self.bundle(rlm="auto", budget=1)["rlm"]["selected"], "off")
            with self.assertRaises(RuntimeError):
                self.bundle(rlm="original")

    def test_rankings_shared_only_for_matching_modes(self):
        with verification_session(), patch("codecompass_slice.lean_ncm._infer") as infer:
            infer.side_effect = lambda batch: [[0.1] * (len(group) - 1) for group in batch]
            self.assertEqual(self.bundle(ncm="original")["ncm"]["selected"], "original")
            self.bundle("critic", ncm="original")
            infer.assert_called_once()
            self.bundle("critic", ncm="auto")
            self.assertEqual(infer.call_count, 2)

    @unittest.skipUnless(os.getenv("CODECOMPASS_TEST_RLM") == "1", "requires pinned upstream RLM")
    def test_restricted_upstream(self):
        with patch("socket.socket", side_effect=AssertionError("network not allowed")):
            result = self.bundle(rlm="original")
        self.assertEqual(result["rlm"]["revision"], RLM_REVISION)
        self.assertEqual(len(result["visited"]), 3)
        self.assertTrue(self.ask.called)
