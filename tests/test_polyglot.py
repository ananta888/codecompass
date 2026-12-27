"""Integration tests for incremental, cross-language navigation."""

import json
import shutil
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

from codecompass_mcp.server import _dispatch_tool
from codecompass_slice.indexer import RepositoryIndexer


@unittest.skipUnless(all(find_spec(p) for p in ("tree_sitter", "tree_sitter_typescript", "tree_sitter_c")), "adapters")
class MixedGraph(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "repo"
        shutil.copytree(Path(__file__).resolve().parents[1] / "examples/polyglot", self.root)
        self.path = self.root.parent / "graph.json"
        self.worker = RepositoryIndexer(repo_root=self.root, index_path=self.path)
        self.args = dict(repo_path=str(self.root), index_path=str(self.path))

    def test_graph_and_relink(self):
        first = self.worker.index().summary
        self.assertTrue(first["quality"]["passed"])
        self.assertEqual(_dispatch_tool("codecompass.quality", self.args)["metrics"]["cross_language_edges"], 2)
        http = next(e for e in json.loads(self.path.read_bytes())["edges"] if e["edge_type"] == "http_calls")
        self.assertEqual(http["field"], "literal_route")
        graph = _dispatch_tool(
            "codecompass.neighborhood",
            dict(self.args, node_id=http["source_id"], direction="outgoing", edge_types=["http_calls", "bridge_calls"]),
        )
        self.assertEqual(len(graph["nodes"]), 3)
        self.assertEqual(len(graph["edges"]), 2)
        self.assertEqual(self.worker.index().summary["incremental"]["reused"], 4)
        server = self.root / "server.py"
        server.write_text(server.read_text().replace("/orders", "/v2/orders"))
        update = self.worker.index().summary
        self.assertEqual(update["incremental"]["parsed"], 1)
        self.assertEqual(update["quality"]["unresolved_routes"], 1)
        self.assertEqual(update["polyglot"]["http_calls"], 0)
        cached = self.path.read_bytes()
        self.worker.index(incremental=False)
        self.assertEqual(cached, self.path.read_bytes())

    def test_no_guessing(self):
        (self.root / "orders.c").unlink()
        (self.root / "other.py").write_text('@app.get("/orders")\ndef duplicate(): pass\n')
        summary = self.worker.index().summary
        self.assertFalse(summary["quality"]["passed"])
        self.assertEqual(summary["quality"]["invalid_bridges"], 1)
        self.assertEqual(summary["quality"]["ambiguous_routes"], 1)
        self.assertEqual(summary["polyglot"]["http_calls"], 0)
        self.assertFalse(_dispatch_tool("codecompass.quality", self.args)["passed"])

    def test_distinct_methods(self):
        (self.root / "server.py").write_text('@app.route("/orders", methods=["GET","POST"])\ndef orders(): pass\n')
        (self.root / "client.ts").write_text("""function run() {
          fetch("/orders?q=2"); fetch("/orders", {method:"POST"});
          fetch("/orders", opts); fetch("https://example.org/orders");
        }""")
        summary = self.worker.index().summary
        self.assertEqual(summary["polyglot"]["http_calls"], 2)
        self.assertEqual(summary["polyglot"]["contract_issue_count"], 0)
        self.assertTrue(_dispatch_tool("codecompass.quality", self.args)["passed"])
