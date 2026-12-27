"""Regression cases for module bindings and source snapshot integrity."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from codecompass_slice.indexer import RepositoryIndexer
from codecompass_slice.manifest import scan_repository
from codecompass_slice.python_symbols import build_python_symbol_index, graph_imports

LIBRARY = {
    "pkg/one.py": "def run(): pass\nclass Worker:\n    def run(self): pass\n",
    "pkg/two.py": "def run(): pass\nclass Worker:\n    def run(self): pass\n",
    "pkg/__init__.py": "from .one import run as start\n",
    "unrelated.py": "def bogus(): pass\n",
}
CALLER = "pkg/sub/main.py"


class ResolutionTests(unittest.TestCase):
    def targets(self, code, sources=LIBRARY):
        result = build_python_symbol_index({**sources, CALLER: code})
        return [e.target_symbol_id for e in result.call_edges_by_file[CALLER]]

    def test_explicit_bindings(self):
        for statement, call in [
            ("from pkg.one import run", "run()"),
            ("from pkg.one import run as go", "go()"),
            ("from ..one import run as go", "go()"),
            ("import pkg.one as mod", "mod.run()"),
            ("from .. import one as m", "m.run()"),
            ("import pkg.one", "pkg.one.run()"),
            ("from pkg import start", "start()"),
        ]:
            with self.subTest(statement=statement):
                self.assertEqual(self.targets(f"{statement}\ndef caller(): {call}\n"), ["py:pkg/one.py::run"])

    def test_class_methods(self):
        for statement, call in [
            ("from ..one import Worker as W", "W.run(None)"),
            ("import pkg.one as mod", "mod.Worker.run(None)"),
        ]:
            self.assertEqual(self.targets(f"{statement}\ndef caller(): {call}\n"), ["py:pkg/one.py::Worker.run"])
        code = ("class Client:\n    def run(self): pass\n    def f(self): self.run()\n"
                "    @classmethod\n    def g(cls): cls.run(None)\n")
        self.assertEqual(self.targets(code), [f"py:{CALLER}::Client.run"]*2)

    def test_reject_false_global_fallback(self):
        for code in (
            "from external import bogus\ndef f(): bogus()",
            "import external as x\ndef f(): x.bogus()",
            "from pkg.one import run as bogus\ndef f(bogus): bogus()",
            "from pkg.one import run as x\nfrom pkg.two import run as x\ndef f(): x()",
            "from ...one import run as bogus\ndef f(): bogus()",
            "class Client:\n    def f(self): self.bogus()",
            "def f(): run()",
        ):
            with self.subTest(code=code):
                self.assertEqual(self.targets(code), [])

    def test_cycles_and_duplicate_modules(self):
        self.assertEqual(self.targets("from a import fn\ndef f(): fn()", {
            "a.py": "from b import fn", "b.py": "from a import fn",
        }), [])
        self.assertEqual(self.targets("from a import fn\ndef f(): fn()", {
            "a.py": "def fn(): pass", "a/__init__.py": "def fn(): pass",
        }), [])

    def test_graph_imports_and_order(self):
        sources = {**LIBRARY, CALLER: "from .. import one as a\nimport pkg.two as b, unrelated\n"}
        idx = build_python_symbol_index(sources)
        self.assertEqual(idx, build_python_symbol_index(dict(reversed(list(sources.items())))))
        normalized = graph_imports(idx)
        paths = [imp.raw_module for imp in normalized.modules_by_file[CALLER].imports]
        self.assertEqual(paths, ["pkg.one", "pkg.two", "unrelated"])
        self.assertEqual(idx.modules_by_file[CALLER].imports[0].raw_module, "..")
        self.assertEqual(normalized.modules_by_file["pkg/__init__.py"].imports[0].raw_module, "pkg.one")

    def test_generated_files_excluded_from_identity(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"app.py").write_bytes(b"def f(): pass\r\n")
            index = RepositoryIndexer(repo_root=root, index_path=root/"graph.json")
            first = index.index()
            second = index.index()
            self.assertEqual(first.manifest_hash, second.manifest_hash)
            self.assertEqual(second.summary["file_count"], 1)

    def test_reject_stale_snapshots(self):
        for suffix in (".lean", ".py"):
            with TemporaryDirectory() as tmp:
                root = Path(tmp)
                path = root / ("source"+suffix)
                path.write_bytes(b"# X\r\n")
                snapshot = scan_repository(root)
                index = RepositoryIndexer(repo_root=root, index_path=root/"graph.json")
                with patch("codecompass_slice.indexer.scan_repository", return_value=snapshot):
                    for raw in (b"# Y\r\n", b"# longer", None):
                        if raw is None:
                            path.unlink()
                        else:
                            path.write_bytes(raw)
                        with self.assertRaisesRegex(ValueError, "snapshot_changed"):
                            index.index()
                        self.assertFalse((root/"graph.json").exists())
                        self.assertFalse(index.manifest_path.exists())
