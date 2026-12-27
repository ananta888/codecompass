"""Contract, graph and transfer regressions. Optional toolchains are opt in."""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from codecompass_slice.indexer import RepositoryIndexer
from codecompass_slice.query_service import SliceQueryService
from codecompass_slice.verify import TOOLS, verify
from codecompass_slice.verify_model import LOW, contract, evaluate, parse
from codecompass_slice.verify_repair import suggest

SPEC = {
    "version": 1,
    "requires": [-100, 100],
    "ensures": [{"when": "x >= 0", "result": "x"}, {"when": None, "result": "-x"}],
}
CASES = {
    ".py": "def magnitude(x: int) -> int:\n    if x < 0:\n        return -x\n    return x\n",
    ".c": "int magnitude(int x){ if(x < 0) return -x; return x; }",
    ".js": "function magnitude(x){ if(x < 0){return -x;} return x; }",
}


class ModelTests(unittest.TestCase):
    def test_equivalent_ir_and_values(self):
        models = [parse(code, ext)[1] for ext, code in CASES.items()]
        for rules in models:
            self.assertEqual(rules, models[0])
            self.assertTrue(all(evaluate(rules, x) == abs(x) for x in range(-100, 101)))

    def test_reject_unsupported(self):
        for ext, code in [
            (".py", "def f(x): return x*x"),
            (".c", "int f(int x){return x/2;}"),
            (".py", "def f(x): return print(x)"),
            (".js", "function f(x){return\nx;}"),
            (".js", "function f(x){return 01;}"),
            (".py", "def f(x=1):return x"),
            (".py", "def f(x):\n while x: x -= 1\n return x"),
        ]:
            with self.subTest(code=code), self.assertRaises(ValueError):
                parse(code, ext)

    def test_invalid_contracts(self):
        for override in [
            {"requires": [1, -1]},
            {"requires": [False, 2]},
            {"version": 2},
            {"ensures": []},
            {"ensures": [{"when": "x>0", "result": "x"}]},
            {"ensures": [{"when": None, "result": "foo()"}]},
        ]:
            with self.assertRaises(ValueError):
                contract({**SPEC, **override})

    def test_field_chain_and_short_ambiguous_prompt(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            src.mkdir()
            (src / "A.lean").write_text("lemma twist : True := trivial\nlemma Data.familyEvidence : True := trivial\n")
            (src / "B.lean").write_text("import A\nlemma goalStatement : True := D.familyEvidence.elim\n")
            index = Path(tmp) / "index.json"
            RepositoryIndexer(repo_root=src, index_path=index).index()
            svc = SliceQueryService(repo_root=src, index_path=index)
            rows = svc.query("Explain twist in goalStatement")["lean_evidence"]
            self.assertEqual([r["id"].split("::")[-1] for r in rows], ["goalStatement", "Data.familyEvidence"])
            self.assertEqual(rows[1]["via"], rows[0]["id"])
            self.assertTrue(rows[1]["heuristic"])


@unittest.skipUnless(importlib.util.find_spec("z3"), "optional z3-solver")
class SolverTests(unittest.TestCase):
    def test_identity_across_languages(self):
        reports = [verify(code, ext, SPEC) for ext, code in CASES.items()]
        self.assertEqual(len({r["identity"] for r in reports}), 3)
        for report in reports:
            self.assertTrue(report["accepted"])
            self.assertEqual([p["reach"]["status"] for p in report["paths"]], ["sat", "sat"])
            self.assertTrue({-100, -1, 0, 1, 100} <= {t["x"] for t in report["tests"]})

    def test_unreachable_and_overflow(self):
        a = verify("def f(x):\n if x>100:return 1\n return x", ".py", SPEC)
        self.assertEqual(a["paths"][0]["reach"]["status"], "unsat")
        spec = {**SPEC, "requires": [LOW, 100]}
        c = verify(CASES[".c"], ".c", spec, ["replay"])
        self.assertEqual(c["status"], "undefined_c_overflow")
        self.assertEqual(c["tools"]["replay"]["status"], "skipped_overflow_risk")
        self.assertTrue(verify(CASES[".py"], ".py", spec)["accepted"])

    def test_contract_bound_regressions(self):
        r = verify(CASES[".c"], ".c", SPEC)
        vectors = {
            "schema": "codecompass.vectors.v1",
            "cases": [{"x": -43, "expected": 43}],
            "contract_sha256": r["contract_sha256"],
        }
        replay = verify(CASES[".js"], ".js", SPEC, regression=vectors)
        self.assertIn(-43, [t["x"] for t in replay["tests"]])
        with self.assertRaises(ValueError):
            verify(CASES[".js"], ".js", {**SPEC, "requires": [-99, 100]}, regression=vectors)
        vectors["cases"][0]["expected"] = 42
        with self.assertRaises(ValueError):
            verify(CASES[".js"], ".js", SPEC, regression=vectors)

    def test_unknown_is_not_success(self):
        with patch("codecompass_slice.verify.solve", return_value=("unknown", [], [])):
            self.assertFalse(verify(CASES[".py"], ".py", SPEC)["accepted"])
        with patch("codecompass_slice.verify.check", return_value={"status": "timeout"}):
            self.assertFalse(verify(CASES[".py"], ".py", SPEC, ["lean"])["accepted"])

    def test_repair_does_not_change_contract(self):
        for ext, code in CASES.items():
            bad = code.replace("-x", "x")
            r = verify(bad, ext, SPEC)
            self.assertEqual(r["status"], "counterexample")
            proposal = suggest(r, bad, ext, [], 2000)
            self.assertTrue(proposal["verification"]["accepted"])
            self.assertEqual(proposal["verification"]["contract_sha256"], r["contract_sha256"])

    def test_cli_and_graph(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            source, doc, index, vectors = [d / f for f in ("a.c", "a.json", "graph.json", "vectors.json")]
            source.write_text(CASES[".c"].replace("-x", "x"))
            doc.write_text(json.dumps(SPEC))
            call = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "codecompass_slice",
                    "verify",
                    str(source),
                    str(doc),
                    "--graph",
                    str(index),
                    "--tests",
                    str(vectors),
                    "--suggest",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(call.returncode, 1)
            report = json.loads(call.stdout)
            self.assertEqual(report["repair"]["status"], "proposal")
            self.assertEqual(json.loads(vectors.read_text())["contract_sha256"], report["contract_sha256"])
            row = SliceQueryService(repo_root=d, index_path=index).node("subject")
            self.assertTrue(any(e["edge_type"] == "counterexample" for e in row["outgoing"]))

    @unittest.skipUnless(os.environ.get("CC_VERIFY_ALL") == "1", "set CC_VERIFY_ALL=1 with all runners")
    def test_full_toolchains_and_mutations(self):
        for ext, code in CASES.items():
            with self.subTest(ext=ext):
                good = verify(code, ext, SPEC, TOOLS)
                self.assertTrue(good["accepted"], good["tools"])
                self.assertEqual(good["tools"]["lean"]["status"], "proved_model")
                self.assertTrue(good["tools"]["klee"]["generated_inputs"])
                bad = verify(code.replace("-x", "x"), ext, SPEC, TOOLS)
                for tool in ("crosshair", "hypothesis", "klee"):
                    self.assertEqual(bad["tools"][tool]["status"], "counterexample")
                self.assertEqual(bad["tools"]["lean"]["status"], "unproved")
                self.assertFalse(bad["accepted"])

    @unittest.skipUnless(os.environ.get("CC_VERIFY_ALL") == "1", "requires node and cc")
    def test_native_fixtures_against_contract(self):
        # Only run repository-owned fixture strings, never supplied source files.
        xs = list(range(-100, 101))
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "sample.c").write_text(
                "#include <stdio.h>\n"
                + CASES[".c"]
                + '\nint main(void){for(int i=-100;i<=100;i++)printf("%d\\n",magnitude(i));}'
            )
            subprocess.run(["cc", "-std=c11", "sample.c", "-o", "native"], cwd=d, check=True, timeout=10)
            commands = [
                [str(d / "native")],
                [sys.executable, "-I", "-c", CASES[".py"] + "for i in range(-100,101):print(magnitude(i))"],
                ["node", "-e", CASES[".js"] + ";for(let i=-100;i<=100;i++)console.log(magnitude(i))"],
            ]
            for command in commands:
                out = subprocess.check_output(command, cwd=d, timeout=10, text=True)
                self.assertEqual(list(map(int, out.splitlines())), list(map(abs, xs)))
