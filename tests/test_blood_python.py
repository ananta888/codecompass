"""Exercise the same translation and evidence pipeline as the CLI."""

import hashlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from codecompass_slice.blood_checks import run_cases
from codecompass_slice.blood_python import MAX, MIN, translate
from codecompass_slice.blood_symbols import BloodError
from codecompass_slice.cli import main
from codecompass_slice.query_service import SliceQueryService

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/blood/clip.blood"
GRAMMAR = find_spec("codecompass_blood_grammar") and find_spec("tree_sitter")


@unittest.skipUnless(GRAMMAR, "requires pinned Blood grammar")
class BloodPythonTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.source = self.repo / "spec.blood"
        self.source.write_bytes(EXAMPLE.read_bytes())
        self.out = self.root / "bundle"

    def run_cli(self, *extra: str) -> tuple[int, dict]:
        args = ["blood", "--repo", str(self.repo), "--source", "spec.blood", "--out", str(self.out)]
        output = io.StringIO()
        with redirect_stdout(output):
            status = main([*args, *extra])
        return status, json.loads(output.getvalue())

    def test_graph_binds_separate_receipts_and_source_map_to_exact_bytes(self) -> None:
        status, response = self.run_cli("--test")
        self.assertEqual(status, 0)
        receipt = (self.out / "receipt.json").read_bytes()
        self.assertEqual(hashlib.sha256(receipt).hexdigest(), response["receipt_sha256"])
        report = json.loads(receipt)
        self.assertEqual(report["blood"]["status"], "subset_checked")
        self.assertEqual(report["blood"]["proof"], "none")
        self.assertEqual(report["python"]["status"], "sampled")
        self.assertFalse(report["python"]["equivalence_proved"])
        self.assertEqual(report["python"]["differential_cases"], 0)
        sources = self.out / "sources"
        for name, digest in report["files"].items():
            self.assertEqual(hashlib.sha256((sources / name).read_bytes()).hexdigest(), digest)
        mapper = json.loads((self.out / "map.json").read_bytes())
        self.assertEqual(mapper["files"], report["files"])
        body = next(m for m in mapper["entries"] if m["role"] == "body")
        self.assertIn(b"if x < 0", self.source.read_bytes()[body["source"]["byte_start"] : body["source"]["byte_end"]])
        code = (sources / "translation.py").read_text().splitlines()
        self.assertIn("if (x < 0)", code[body["python_line_start"] - 1])
        graph = SliceQueryService(repo_root=sources, index_path=self.out / "graph.json")
        target = graph.node("py:translation.py::clip")
        self.assertTrue(any(e["edge_type"] == "translated_to" for e in target["incoming"]))
        for side in ("blood", "python"):
            node = graph.node("receipt:" + side)["node"]
            self.assertEqual(node["source_record"]["attributes"]["files"], report["files"])
        self.assertEqual(self.run_cli()[0], 1)
        self.assertEqual((self.out / "receipt.json").read_bytes(), receipt)

    @unittest.skipUnless(find_spec("hypothesis"), "requires Hypothesis")
    def test_generated_clip_obeys_bounds_and_is_idempotent(self) -> None:
        program = translate(self.source.read_text())
        cases, version = run_cases(program, True)
        self.assertTrue(version)
        self.assertGreater(len(cases), 25)
        for case in cases:
            x, ceiling = case["args"]
            if ceiling < 0:
                self.assertEqual(case["outcome"], "requires_violation")
            else:
                self.assertEqual(case["result"], min(max(0, x), ceiling))
        # Replay the resulting values through the checked, fixed example.
        namespace = {}
        exec(compile(program.python, "translation.py", "exec"), namespace)
        clip = namespace["clip"]
        for case in cases:
            if case["outcome"] == "returned":
                self.assertEqual(clip(case["result"], case["args"][1]), case["result"])
        for invalid in (True, 1.5, "1"):
            with self.assertRaises(TypeError):
                clip(invalid, 1)
        with self.assertRaises(OverflowError):
            clip(MAX + 1, 0)

    def test_each_intermediate_traps_and_only_selected_branch_runs(self) -> None:
        for expression, trigger in [("(x + 1) - 1", MAX), ("x - 1", MIN), ("-x", MIN), ("x * 2", MAX)]:
            with self.subTest(expression=expression):
                code = f"namespace app\npub fn f(x: i64) -> i64 {{ {expression} }}"
                cases, _ = run_cases(translate(code), False)
                case = next(c for c in cases if c["args"] == [trigger])
                self.assertEqual(case["outcome"], "integer_overflow")
        program = translate("namespace app\npub fn f(x: i64) -> bool { x == 0 || (if x > 0 { x > 0 } else { x < 0 }) }")
        cases, _ = run_cases(program, False)
        self.assertTrue(all(c["result"] is True for c in cases))
        program = translate("namespace app\npub fn f(x: i64) -> bool { x < 0 && -x > 0 }")
        cases, _ = run_cases(program, False)
        self.assertEqual(cases[0]["outcome"], "integer_overflow")
        self.assertFalse(cases[-1]["result"])
        program = translate("namespace app\npub fn f(x: i64) -> bool { x > 0 && -x > 0 }")
        cases, _ = run_cases(program, False)
        self.assertIs(cases[0]["result"], False)
        program = translate("namespace app\npub fn f(x: i64, b: bool) -> i64 { if !b { x } else { -x } }")
        cases, _ = run_cases(program, False)
        self.assertEqual(cases[0]["result"], MIN)
        self.assertEqual(cases[1]["outcome"], "integer_overflow")

    def test_contract_counterexample_is_recorded_and_fails_cli(self) -> None:
        self.source.write_text("namespace app\npub fn f(x: i64) -> i64 ensures { r => r > 0 } { x }")
        code, result = self.run_cli("--test")
        self.assertEqual(code, 1)
        self.assertEqual(result["python"], "counterexample")
        report = json.loads((self.out / "receipt.json").read_bytes())
        self.assertEqual(report["python"]["cases"][0]["outcome"], "ensures_violation")

    def test_rejects_unsupported_source_before_execution(self) -> None:
        invalid = [
            "needs { std.Fs } { x }",
            "fails { Error } { x }",
            "{ fail Broken }",
            "{ x / 2 }",
            "{ x % 2 }",
            "{ std.run(x) }",
            "{ x ; }",
            "{ 9223372036854775808 }",
            "{ x + true }",
            "{ if x { 0 } else { x } }",
            "{ if true { x } }",
            "{ (x,) }",
            "{ x } fn hidden() {}",
            "requires x { x }",
            "ensures { r => unknown } { x }",
            "ensures { r => r + 1 > 0 } { x }",
            "{ x",
            "{ x + 1.0 }",
            "{ x << 1 }",
        ]
        for tail in invalid:
            with self.subTest(tail=tail), self.assertRaises(BloodError):
                translate("namespace app\npub fn f(x: i64) -> i64 " + tail)
        for head in [
            "@overflow(wrap) pub fn f(x: i64)",
            "pub fn f(x: i64 = 3)",
            "pub fn f(x: u64)",
            "pub fn f(mut x: i64)",
            "pub fn f(x: i64, x: i64)",
            "pub fn type(x: i64)",
        ]:
            with self.subTest(head=head), self.assertRaises(BloodError):
                translate("namespace app\n" + head + " -> i64 { x }")
        self.source.write_text("namespace app\npub fn f(x: i64) -> i64 needs { Foo } { x }")
        with patch("subprocess.run", side_effect=AssertionError):
            self.assertEqual(self.run_cli("--test")[0], 1)
        self.assertFalse(self.out.exists())

    def test_bad_compiler_digest_cannot_start_a_process_or_emit_receipt(self) -> None:
        with patch("subprocess.run", side_effect=AssertionError):
            status, _ = self.run_cli("--compiler", str(self.source), "--compiler-sha256", "0" * 64)
        self.assertEqual(status, 1)
        self.assertFalse(self.out.exists())

    def test_isolation_failure_never_falls_back_to_host_execution(self) -> None:
        digest = hashlib.sha256(self.source.read_bytes()).hexdigest()
        with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 1)) as runner:
            status, _ = self.run_cli("--compiler", str(self.source), "--compiler-sha256", digest)
        self.assertEqual(status, 1)
        runner.assert_called_once()
        command = runner.call_args.args[0]
        self.assertEqual(command[0], "/usr/bin/bwrap")
        self.assertIn("--unshare-all", command)
        self.assertIn("--frozen", command)
        self.assertNotIn(str(self.repo), command)
        self.assertFalse(self.out.exists())

    @unittest.skipUnless(find_spec("crosshair"), "requires CrossHair")
    def test_crosshair_does_not_certify_equivalence(self) -> None:
        status, response = self.run_cli("--crosshair")
        self.assertEqual(status, 0, response)
        report = json.loads((self.out / "receipt.json").read_bytes())
        self.assertEqual(report["python"]["crosshair"]["status"], "no_counterexample_reported")
        self.assertFalse(report["python"]["equivalence_proved"])

    @unittest.skipUnless(os.getenv("BLOOD_COMPILER") and os.getenv("BLOOD_SHA256"), "requires trusted Blood runner")
    def test_official_vm_agrees_on_returning_cases(self) -> None:
        status, result = self.run_cli(
            "--test", "--compiler", os.environ["BLOOD_COMPILER"], "--compiler-sha256", os.environ["BLOOD_SHA256"]
        )
        self.assertEqual(status, 0, result)
        report = json.loads((self.out / "receipt.json").read_bytes())
        self.assertEqual(report["python"]["differential_cases"], 15)
        self.assertEqual(report["blood"]["commands"][-1]["assertions"], 15)
        self.assertEqual(report["blood"]["proof"], "none")
