import ast
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.xerj_architecture import ARCHIVE, PROBES, REVISION, TESTS, audit, locate


class StaticAuditTests(unittest.TestCase):
    def test_inventory(self):
        path = Path(__file__).resolve().parents[1] / "docs/xerj-architecture.json"
        report = json.loads(path.read_bytes())
        self.assertEqual(report["revision"], REVISION)
        self.assertEqual(report["archive_sha256"], ARCHIVE)
        self.assertFalse(report["runtime_tested"])
        self.assertFalse(report["signature_verified"])
        self.assertEqual(set(report["paths"]), set(PROBES))
        self.assertEqual(set(TESTS), set(PROBES))
        for name, probes in PROBES.items():
            cases = report["paths"][name]
            self.assertEqual([(r["path"][:-3], r["kind"], r["target"]) for r in cases], probes)
            self.assertTrue(all(r["lines"] and min(r["lines"]) > 0 for r in cases))
            smoke = report["smoke_candidates"][name]
            self.assertFalse(smoke["executed"])
            self.assertEqual(smoke["path"], "tests/" + TESTS[name] + ".py")
            self.assertGreater(smoke["tests_found"], 0)
        self.assertNotIn("approved_reference", report["source_types"])

    def test_reject_before_open(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "wrong.zip"
            path.write_bytes(b"not the host archive")
            with patch("scripts.xerj_architecture.ZipFile", side_effect=AssertionError):
                with self.assertRaises(ValueError):
                    audit(path)

    def test_no_execution_or_textual_call_matches(self):
        tree = ast.parse('# f()\n"f()"\ndef query():\n    return []\nraise RuntimeError()\n')
        self.assertEqual(locate(tree, "invoke", "f"), [])
        self.assertEqual(locate(tree, "empty_default", "query"), [4])
        self.assertEqual(locate(tree, "call", "RuntimeError()"), [5])
        self.assertEqual(locate(ast.parse("def query(): return backend()"), "empty_default", "query"), [])
