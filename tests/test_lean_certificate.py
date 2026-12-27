import shutil
import subprocess
import unittest
from unittest.mock import patch

from codecompass_slice.lean_certificate import _program, certify


def fixture():
    def step(i, depends, sources):
        return dict(index=i, depends=depends, sources=sources, kind="have")

    return dict(
        schema="codecompass.lean_chain.v1",
        warnings=[],
        nodes=[
            dict(number=1, uses=[2], steps=[step(0, [], [2]), step(1, [0], [])]),
            dict(number=2, uses=[], steps=[step(0, [], [])]),
            dict(number=3, uses=[], steps=[step(0, [], [])]),
        ],
        order=[2, 1],
    )


class CertificateTests(unittest.TestCase):
    def test_no_source_in_generated_program(self):
        c = fixture()
        c["nodes"][0]["body"] = "#eval IO.println 123"
        self.assertNotIn("#eval", _program(c))
        for bad in [True, -1, 0.0, "0)]\n#eval IO.println 123"]:
            c["nodes"][0]["steps"][1]["depends"] = [bad]
            self.assertEqual(certify(c)["status"], "rejected")

    def test_fail_closed(self):
        c = fixture()
        self.assertEqual(certify(c, lean="/nonexistent/lean")["status"], "unavailable")
        c["warnings"] = ["ambiguous:2:0"]
        self.assertEqual(certify(c)["status"], "rejected")
        c["warnings"] = []
        c["nodes"][0]["steps"][0]["kind"] = "hole"
        self.assertEqual(certify(c)["status"], "rejected")
        self.assertEqual(certify(None)["status"], "rejected")

    @patch("shutil.which", return_value="/fake/lean")
    @patch("subprocess.run")
    def test_timeout_and_empty_output(self, run, _which):
        run.return_value = subprocess.CompletedProcess([], 0, "", "")
        self.assertEqual(certify(fixture())["status"], "error")
        run.side_effect = subprocess.TimeoutExpired("lean", 1)
        self.assertEqual(certify(fixture())["status"], "timeout")

    @unittest.skipUnless(shutil.which("lean"), "requires local Lean 4")
    def test_kernel_accepts_graph_but_rejects_bad_edges(self):
        c = fixture()
        result = certify(c)
        self.assertEqual(result["status"], "verified", result)
        self.assertEqual(result["scope"], "dependency_graph_only")
        self.assertIn("local_precedence", result["checked"])
        for order in [[1], [2, 3, 1]]:
            c["order"] = order
            self.assertEqual(certify(c)["status"], "rejected")
        c = fixture()
        c["nodes"][0]["steps"][0]["depends"] = [1]
        self.assertEqual(certify(c)["status"], "rejected")
        c = fixture()
        c["nodes"][0]["steps"][0]["sources"] = []
        self.assertEqual(certify(c)["status"], "rejected")
        c = fixture()
        c["nodes"][1]["uses"] = [1]
        c["nodes"][1]["steps"][0]["sources"] = [1]
        self.assertEqual(certify(c)["status"], "rejected")
