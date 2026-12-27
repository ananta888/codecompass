import os
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from codecompass_slice.lean_project_check import check_project


class DeclAuditTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "lakefile.toml").write_text('name = "Check"\n[[lean_lib]]\nname = "Model"\n')
        self.obj = self.root / ".lake/build/lib/lean/Model.olean"

    def audit(self, *names):
        return check_project(self.root, "Model", names, trusted=True)

    def test_requires_trust_and_prebuilt_object(self):
        with patch("codecompass_slice.lean_project_check._run") as run:
            with self.assertRaises(ValueError):
                check_project(self.root, "Model", ["a"])
            self.assertEqual(self.audit("a")["status"], "unavailable")
            run.assert_not_called()

    def test_rejects_nonidentifiers_and_unbounded_time(self):
        for name in ["a\n#eval f", "A.B.Third -/", "foo/bar", "invalid..name", "1", "", "a" * 301]:
            with self.assertRaises(ValueError):
                self.audit(name)
            with self.assertRaises(ValueError):
                check_project(self.root, name, ["x"], trusted=True)
        for t in (0, -1, 301, float("nan")):
            with self.assertRaises(ValueError):
                check_project(self.root, "Model", ["x"], trusted=True, timeout=t)

    def test_missing_diagnostics_timeout_and_errors(self):
        self.obj.parent.mkdir(parents=True)
        self.obj.touch()
        with patch("codecompass_slice.lean_project_check._run") as run:
            for log in ["", "{bad json", "'a' does not depend on any axioms"]:
                run.return_value = (0, log)
                self.assertEqual(self.audit("a")["status"], "failed")
            run.return_value = (1, "error")
            self.assertEqual(self.audit("a")["status"], "failed")
            run.side_effect = subprocess.TimeoutExpired(["lake"], 1)
            self.assertEqual(self.audit("a")["status"], "timeout")

    @unittest.skipUnless(
        os.environ.get("CC_VERIFY_ALL") == "1" and shutil.which("lake"), "requires local Lean and Lake"
    )
    def test_real_project(self):
        (self.root / "Model.lean").write_text(
            "theorem okProof : True := trivial\n"
            "theorem gap : False := by sorry\n"
            "axiom untrusted : False\n"
            "theorem via : False := untrusted\n"
            "theorem extProof (a b : Nat → Nat) (h : ∀ i, a i = b i) : a = b := funext h\n",
            encoding="utf-8",
        )
        subprocess.run(["lake", "build", "Model"], cwd=self.root, capture_output=True, check=True, timeout=60)
        good = self.audit("okProof", "extProof")
        self.assertEqual(good["status"], "accepted", good)
        self.assertEqual(good["checked"][0]["axioms"], [])
        self.assertIn("Quot.sound", good["checked"][1]["axioms"])
        bad = self.audit("gap", "via")
        self.assertEqual(bad["status"], "rejected", bad)
        self.assertEqual(bad["checked"][0]["unexpected"], ["sorryAx"])
        self.assertEqual(bad["checked"][1]["unexpected"], ["untrusted"])
        self.assertEqual(self.audit("absentProof")["status"], "failed")
