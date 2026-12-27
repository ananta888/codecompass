"""Regression tests for on-disk quality checks, including invalid data and stale sources."""

import json
import tempfile
import unittest
from pathlib import Path

from codecompass_slice.indexer import RepositoryIndexer
from codecompass_slice.quality import assess


class QualityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.root = self.out / "repo"
        self.root.mkdir()
        (self.root / "core.py").write_text("def add(x): return x + 1\ndef caller(): return add(unknown())\n")
        (self.root / "second.py").write_text("def caller(): pass\n")
        self.index = self.root / "index.json"
        self.builder = RepositoryIndexer(repo_root=self.root, index_path=self.index)
        self.builder.index()

    def assess(self, **kwargs):
        result = assess(self.root, self.index, **kwargs)
        json.dumps(result, allow_nan=False)
        return result

    def change(self, path, mutate):
        data = json.loads(path.read_bytes())
        mutate(data)
        path.write_text(json.dumps(data))

    def issue(self, code, **kwargs):
        data = self.assess(**kwargs)
        self.assertFalse(data["passed"], data)
        self.assertIn(code, [row["code"] for row in data["issues"]], data)

    def test_quality_and_unresolved(self):
        result = self.assess()
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["metrics"]["ambiguous_names"], 1)
        self.assertEqual(result["metrics"]["unresolved_calls"], 1)
        self.assertEqual(result["metrics"]["unresolved_rate"], 0.5)
        self.assertIsNone(result["questions_sha256"])

    def test_custom_manifest(self):
        manifest = self.out / "custom.json"
        self.builder.manifest_path.replace(manifest)
        self.assertTrue(self.assess(manifest_path=manifest)["passed"])
        self.issue("invalid_input")

    def test_stale_and_forged_hash(self):
        (self.root / "core.py").write_text("def changed(): pass")
        self.issue("stale_files")
        self.builder.index()
        self.change(self.index, lambda data: data["nodes"][0]["source_record"].update(sha256="0" * 64))
        self.issue("file_identity")

    def test_corruption(self):
        self.change(self.index, lambda data: data["edges"][0].update(target_id="missing"))
        self.issue("dangling_edge")
        self.builder.index()
        self.change(self.index, lambda data: data["semantic_nodes"][0]["provenance"].update(line_start=500))
        self.issue("symbol_range")
        self.index.write_bytes(b'{"truncated"')
        self.issue("invalid_input")

    def test_parse_error(self):
        (self.root / "broken.py").write_text("def broken(:\n")
        self.builder.index()
        self.issue("parse_error")

    def test_adapter_diagnostics(self):
        for kind in ("invalid_bridge", "ambiguous_route", "unresolved_route"):
            stats = {"contract_issue_counts": {kind: 1}, "contract_issue_count": 1}
            self.change(self.builder.manifest_path, lambda d: d.update(analysis={"polyglot": stats}))
            if kind == "unresolved_route":
                self.assertTrue(self.assess()["passed"])
            else:
                self.issue(kind)
        self.change(
            self.builder.manifest_path, lambda d: d.update(analysis={"polyglot": {"parse_errors": ["broken.ts"]}})
        )
        self.issue("adapter_parse_error")

    def test_ranking_and_gates(self):
        cases = self.out / "cases.json"
        items = [
            {"id": "p", "query": "add", "paths": ["core.py"]},
            {"id": "a", "query": "caller", "paths": ["core.py", "second.py"]},
            {"id": "n", "query": "unfindableQX99", "paths": []},
        ]
        cases.write_text(json.dumps(items))
        first = self.assess(cases=cases)
        self.assertTrue(first["passed"], first)
        for key in ["top1", "hit_at_5", "mrr_at_5", "ambiguous_complete", "ambiguous_recall", "negative_empty"]:
            self.assertEqual(first["metrics"][key], 1, key)
        baseline = self.out / "prior.json"
        baseline.write_text(json.dumps(first))
        self.assertTrue(self.assess(cases=cases, baseline=baseline)["passed"])
        (self.root / "second.py").write_text("def renamed(): pass\n")
        self.builder.index()
        self.issue("regression", cases=cases, baseline=baseline)
        cases.write_text(json.dumps({"cases": items, "thresholds": {"ambiguous_complete": 1}}))
        self.issue("threshold", cases=cases)
        cases.write_text(json.dumps(items[:1]))
        self.issue("baseline_mismatch", cases=cases, baseline=baseline)
        cases.write_text(json.dumps({"cases": items, "thresholds": {"unknown": 1}}))
        self.issue("invalid_input", cases=cases)

    def test_negative_tsv(self):
        path = self.out / "cases.tsv"
        path.write_text("id\tquery\tpaths\nN1\tadd\t-\n")
        self.assertEqual(self.assess(cases=path)["metrics"]["negative_empty"], 0)

    def test_explicit_bridge_and_invalid_target(self):
        (self.root / "Check.lean").write_text("def verified : Nat := 1\n")
        contract = {
            "from": {"file": "core.py", "symbol": "add"},
            "to": {"file": "Check.lean", "symbol": "verified"},
            "contract": "verified",
        }
        descriptor = self.root / "codecompass.bridges.json"
        descriptor.write_text(json.dumps({"version": 1, "links": [contract]}))
        self.builder.index()
        result = self.assess()
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["metrics"]["bridge_calls"], 1)
        self.assertEqual(result["metrics"]["cross_language_edges"], 1)
        contract["to"]["symbol"] = "missing"
        descriptor.write_text(json.dumps({"version": 1, "links": [contract]}))
        self.builder.index()
        self.issue("invalid_bridge")

    def test_http_boundaries(self):
        try:
            import tree_sitter  # noqa: F401
            import tree_sitter_javascript  # noqa: F401
        except ImportError:
            self.skipTest("optional adapters are not installed")
        (self.root / "front.js").write_text('export function send(){return fetch("/order");}\n')
        route = '@app.get("/order")\ndef retrieve(): return 42\n'
        (self.root / "one.py").write_text(route)
        self.builder.index()
        result = self.assess()
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["metrics"]["http_calls"], 1)
        self.assertEqual(result["metrics"]["cross_language_edges"], 1)
        (self.root / "two.py").write_text(route)
        self.builder.index()
        self.issue("ambiguous_route")
