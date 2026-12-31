"""Agent workflow through RAG, CLI, MCP and optional isolated Blood v0.0.28."""

import io
import itertools
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from codecompass_mcp.server import CodeCompassMcpServer
from codecompass_slice import blood_native
from codecompass_slice.blood import run_domain
from codecompass_slice.blood_checks import digest
from codecompass_slice.blood_python import translate
from codecompass_slice.blood_symbols import BloodError
from codecompass_slice.cli import main

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "examples/blood-agent"
TOOLS = os.getenv("BLOOD_AGENT_TOOLS")
GRID = list(itertools.product(range(16), repeat=2))
# Independent reference functions. Each mutation still satisfies the runtime contract.
FAMILIES = {
    "next_cursor": (lambda x, y: min(x + 1, y), "cursor + 1", "cursor + 0", 120),
    "index_error": (lambda x, y: int(x not in range(y)), "offset >= length", "offset > length", 16),
    "distance": (lambda x, y: abs(x - y), "right - left", "right - right", 120),
}


def cli(*args):
    stream = io.StringIO()
    with redirect_stdout(stream):
        status = main(list(map(str, args)))
    return status, json.loads(stream.getvalue())


def mcp(**args):
    result = CodeCompassMcpServer().handle_message(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "codecompass.blood", "arguments": args},
        }
    )["result"]
    return result["isError"], json.loads(result["content"][0]["text"])


@unittest.skipUnless(find_spec("codecompass_blood_grammar") and find_spec("tree_sitter"), "requires Blood grammar")
class AgentTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.file = self.repo / "spec.blood"
        self.file.write_bytes((FIXTURES / "distance.blood").read_bytes())
        self.out = self.root / "out"

    def test_query_to_mcp_to_graph_with_exact_source_binding(self):
        index = self.root / "index.json"
        common = ("--repo", self.repo, "--index", index)
        self.assertEqual(cli("index", *common, "--strict")[0], 0)
        code, reply = cli("query", *common, "--question", "distance")
        self.assertEqual(code, 0)
        (hit,) = reply["results"]
        args = dict(source=hit["path"], source_sha256=hit["source_sha256"], domain="0..15")
        with patch.dict(os.environ, {}, clear=True):
            self.assertTrue(mcp(**args)[0])
            os.environ.update(CODECOMPASS_BLOOD_ROOT=str(self.repo), CODECOMPASS_BLOOD_OUT=str(self.root))
            for invalid in ({"out": "/tmp/x"}, {"compiler": "/tmp/x"}, {"native": "false"}, {"native": True}):
                self.assertTrue(mcp(**args, **invalid)[0])
            failed, payload = mcp(**args)
            self.assertFalse(failed, payload)
            self.assertEqual(payload["native_parity"], "not_requested")
            self.assertEqual(payload["blood"], "subset_checked")
            bundle = Path(payload["out"])
            for side in ("python", "blood"):
                code, node = cli(
                    "node",
                    "--repo",
                    bundle / "sources",
                    "--index",
                    bundle / "graph.json",
                    "--node-id",
                    "receipt:" + side,
                )
                self.assertEqual(code, 0)
                attr = node["node"]["source_record"]["attributes"]
                self.assertEqual(attr["receipt_sha256"], digest((bundle / "receipt.json").read_bytes()))
                self.assertEqual(attr["domain"]["cases"], 256)
                self.assertEqual(attr["proof"], "none")
                self.assertNotIn("cases", attr)
            failed, negative = mcp(**{**args, "domain": "15..16"})
            self.assertTrue(failed)
            self.assertEqual(negative["python"], "domain_failed")
            self.file.write_bytes(self.file.read_bytes() + b"\n")
            with patch("subprocess.run", side_effect=AssertionError):
                self.assertIn("SHA-256 mismatch", mcp(**args)[1]["message"])

    def test_no_execution_or_output_on_invalid_input(self):
        common = ("blood", "--repo", self.repo, "--source", self.file.name, "--out", self.out)
        with patch("subprocess.run", side_effect=AssertionError):
            for domain in ("", "0..16", "1..0", "-1..2", "0..1.0", "9223372036854775808..9223372036854775808"):
                self.assertEqual(cli(*common, "--domain=" + domain)[0], 1)
            for extra in (
                ("--native-tools", self.root),
                ("--domain", "0..1", "--test"),
                ("--domain", "0..1", "--source-sha256", "0" * 64),
            ):
                self.assertEqual(cli(*common, *extra)[0], 1)
            for body, reason in (
                ("bool { x == 0 }", "requires i64"),
                ("i64 fails { Broken } { x }", "fails_clause"),
                ("i64 needs { std.Fs } { x }", "needs_clause"),
                ("i64 { x / 2 }", "unsupported /"),
                ("(i64, i64) { (x, x) }", "tuple_type"),
                ("i64 { unknown(x) }", "call_expr"),
            ):
                self.file.write_text("namespace testns\npub fn f(x: i64) -> " + body)
                status, failure = cli(*common, "--domain", "0..1")
                self.assertEqual(status, 1)
                self.assertIn(reason, failure["message"])
            self.file.unlink()
            self.file.symlink_to(FIXTURES / "distance.blood")
            self.assertEqual(cli(*common, "--domain", "0..1")[0], 1)
            self.assertFalse(self.out.exists())

    def test_domain_rejects_even_one_trap_and_never_drops_inputs(self):
        for body, reason in [
            ("requires x > 0 { x }", "requires_violation"),
            ("ensures { r => r > 0 } { x }", "ensures_violation"),
            ("{ x + 9223372036854775807 }", "integer_overflow"),
        ]:
            self.file.write_text("namespace coding\npub fn f(x: i64) -> i64 " + body)
            out = self.root / reason
            with patch("codecompass_slice.blood.check_native", side_effect=AssertionError):
                status, result = cli(
                    "blood",
                    "--repo",
                    self.repo,
                    "--source",
                    self.file.name,
                    "--out",
                    out,
                    "--domain",
                    "0..1",
                    "--native-tools",
                    self.root / "tools",
                )
            self.assertEqual(status, 1)
            self.assertFalse(result["passed"])
            self.assertEqual(result["native_parity"], "not_run")
            receipt = json.loads((out / "receipt.json").read_bytes())
            self.assertCountEqual([c["outcome"] for c in receipt["python"]["cases"]], ["returned", reason])

    def test_all_families_independent_oracles_and_invariants(self):
        for name, (oracle, *_) in FAMILIES.items():
            out = self.root / name
            result = run_domain(FIXTURES, name + ".blood", out, "0..15")
            self.assertTrue(result["passed"])
            cases = json.loads((out / "receipt.json").read_bytes())["python"]["cases"]
            self.assertEqual([tuple(c["args"]) for c in cases], GRID)
            values = {tuple(c["args"]): c["result"] for c in cases}
            self.assertEqual(values, {pair: oracle(*pair) for pair in GRID})
            for (x, y), value in values.items():
                if name == "distance":
                    self.assertEqual(value, values[y, x])
                    self.assertEqual(value == 0, x == y)
                if name == "next_cursor":
                    self.assertLessEqual(value, y)
                    self.assertGreaterEqual(values[value, y], value)
                if name == "index_error":
                    self.assertEqual(values[x, 0], 1)
                    self.assertEqual(values[x, x], 1)

    def test_release_pins_and_bad_toolchain(self):
        pins = json.loads((ROOT / "docs/blood-water-sources.json").read_bytes())
        compiler = pins["compiler"]
        self.assertEqual(blood_native.BINARY, compiler["binary_sha256"])
        self.assertEqual(blood_native.LICENSE, compiler["license_sha256"])
        self.assertEqual(blood_native.STORE, compiler["store_sha256"])
        self.assertEqual(blood_native.CLANG, pins["clang"]["tree_sha256"])
        with self.assertRaises(BloodError):
            run_domain(self.repo, self.file.name, self.out, "0..1", native_tools=self.root)
        self.assertFalse(self.out.exists())

    @unittest.skipUnless(TOOLS, "set BLOOD_AGENT_TOOLS for trusted native compiler")
    def test_native_single_argument_partial_row_negative_outputs(self):
        self.file.write_text("namespace coding\npub fn negate(x: i64) -> i64 { -x }")
        result = run_domain(self.repo, self.file.name, self.out, "3..19", native_tools=Path(TOOLS))
        self.assertEqual(result["native_parity"], "finite_match")
        report = json.loads((self.out / "native/native.json").read_bytes())
        self.assertEqual(blood_native.observations(report, "coding", 17), list(range(-3, -20, -1)))
        for change in ({"cached": False}, {"passed": 1}, {"refusals": ["native"]}, {"choices": []}):
            with patch.dict(report, change), self.assertRaises(BloodError):
                blood_native.observations(report, "coding", 17)

    @unittest.skipUnless(TOOLS, "set BLOOD_AGENT_TOOLS for trusted native compiler")
    def test_native_families_and_wrong_lowerings(self):
        for name, (oracle, old, new, errors) in FAMILIES.items():
            path = name + ".blood"
            program = translate((FIXTURES / path).read_text())
            for mutate in (False, True):
                with self.subTest(name=name, mutate=mutate):
                    out = self.root / f"{name}-{mutate}"
                    python = program.python.replace(old, new) if mutate else program.python
                    with patch("codecompass_slice.blood.translate", return_value=replace(program, python=python)):
                        code, result = cli(
                            "blood",
                            "--repo",
                            FIXTURES,
                            "--source",
                            path,
                            "--out",
                            out,
                            "--domain",
                            "0..15",
                            "--native-tools",
                            TOOLS,
                        )
                    self.assertEqual(code, int(mutate), result)
                    self.assertEqual(result["native_parity"], "mismatch" if mutate else "finite_match")
                    self.assertEqual(result["mismatch_count"], errors if mutate else 0)
                    self.assertFalse(result["equivalence_proved"])
                    receipt = json.loads((out / "receipt.json").read_bytes())
                    for file, pin in receipt["blood"]["evidence"].items():
                        self.assertEqual(digest((out / "native" / file).read_bytes()), pin)
                    report = json.loads((out / "native/native.json").read_bytes())
                    self.assertEqual(blood_native.observations(report, "coding", 256), [oracle(*p) for p in GRID])
                    self.assertEqual(receipt["python"]["differential_cases"], 256)
                    self.assertEqual(receipt["blood"]["runtime_cases"], 256)
                    self.assertEqual(receipt["blood"]["proof"], "none")
                    self.assertNotIn("assert", (out / "native/spec_tests.blood").read_text())
                    row = report["choices"][1]
                    for change in ({"cached": True}, {"name": "coding.row_0"}, {"engine": "vm"}, {"observation": {}}):
                        with patch.dict(row, change), self.assertRaises(BloodError):
                            blood_native.observations(report, "coding", 256)
                    row["observation"]["stderr"] = row["observation"]["stderr"].replace(":21:", ":22:")
                    with self.assertRaises(BloodError):
                        blood_native.observations(report, "coding", 256)
