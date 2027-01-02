"""Cross-file and negative examples for the optional language adapters."""

import json
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from codecompass_slice.adapters import LANGUAGES, link, parse_file

INSTALLED = all(find_spec("tree_sitter_" + lang) for lang in LANGUAGES) and find_spec("tree_sitter")


_DORY_CASES = (
    ("viewer/dory-native/full/bridge.cpp", b"Module['progress']", b"Module['progress'"),
    ("viewer/dory-native/wasm/action.cpp", b"LIBLLAMA_VERSION", b"LIBLLAMA_VERSION("),
    ("viewer/dory-native/wasm/messages.hpp", b"raw, frame", b"raw, )"),
)


class OptionalAdapters(unittest.TestCase):
    def test_dependency_failure_has_no_invented_symbols(self):
        with patch("codecompass_slice.adapters.parse._grammar", side_effect=ImportError()):
            data = parse_file("X.java", "java", "class X {}")
        records, stats = link({"X.java": data})
        self.assertEqual(records, [])
        self.assertEqual(stats["parse_errors"], ["X.java:parser_unavailable:java"])

    def test_dory_macro_view_requires_reviewed_path_and_bytes(self):
        from codecompass_slice.adapters.parse import _dory_cpp_view

        for path, token, broken in _DORY_CASES:
            with self.subTest(path=path):
                raw = (Path(__file__).resolve().parents[1] / path).read_bytes()
                view = _dory_cpp_view(path, raw)
                self.assertNotEqual(view, raw)
                self.assertEqual(len(view), len(raw))
                self.assertTrue(all(a == b or b == 32 and a != 10 for a, b in zip(raw, view)))
                for other in ("third_party/" + path, "./" + path, path.upper(), Path(path).name):
                    self.assertEqual(_dory_cpp_view(other, raw), raw)
                for changed in (raw.replace(token, broken), raw + b"\nint broken( {\n", raw + b"\n"):
                    self.assertNotEqual(changed, raw)
                    self.assertEqual(_dory_cpp_view(path, changed), changed)

    def test_unknown_language(self):
        with self.assertRaises(ValueError):
            parse_file("x.txt", "text", "anything")


@unittest.skipUnless(INSTALLED, "Install the adapters extra to test native grammars")
class LanguageTests(unittest.TestCase):
    def analyze(self, files):
        data = {path: parse_file(path, lang, source) for path, (lang, source) in files.items()}
        records, stats = link(data)
        self.assertEqual(stats["parse_errors"], [])
        cached = json.loads(json.dumps(dict(reversed(list(data.items()))), sort_keys=True))
        self.assertEqual(link(cached), (records, stats))
        edges = [e for e in records if e.get("type") == "calls_probable_target"]
        self.assertTrue(all(e["heuristic"] for e in edges))
        self.assertEqual(len(edges), stats["call_edge_count"])
        self.assertEqual(sum(r.get("type") == "contains" for r in records), stats["symbol_count"])
        self.assertEqual(
            sum(r.get("_provenance", {}).get("output_kind") == "semantic_nodes" for r in records), stats["symbol_count"]
        )
        self.assertEqual(sum(r.get("type") == "imports" for r in records), stats["import_edge_count"])
        calls = {(r["source"].split("::")[-1], r["target"].split("::")[-1]) for r in edges}
        return data, stats, calls

    def test_javascript_alias_default_and_namespace(self):
        _, s, c = self.analyze(
            {
                "src/ops.js": ("javascript", "export function run(){}; export default class Ops { static start(){} }"),
                "ui.jsx": (
                    "javascript",
                    """import A, {run as r} from './src/ops';
import * as ops from './src/ops';
function View(){ A.start(); r(); ops.run(); return <span>{r()}</span> }""",
                ),
            }
        )
        self.assertEqual(c, {("View", "Ops.start"), ("View", "run")})
        self.assertEqual(s["unresolved_call_sites"], 0)
        self.assertEqual(s["import_edge_count"], 1)

    def test_tsx_and_multibyte_ranges(self):
        code = "// 𝛂😀\r\nexport const View = (p:string) => (\r\n <i>{label(p)}</i>\r\n);"
        d, s, c = self.analyze(
            {
                "view.tsx": ("typescript", "import {label} from './format.js';\r\n" + code),
                "format.ts": ("typescript", "export function label(x:string){return x}"),
            }
        )
        self.assertEqual(c, {("View", "label")})
        sym = d["view.tsx"]["symbols"][0]
        self.assertEqual([sym["line_start"], sym["line_end"]], [3, 5])
        self.assertEqual(
            code.encode()[sym["byte_start"] - len("import {label} from './format.js';\r\n") :].decode()[:-1],
            "View = (p:string) => (\r\n <i>{label(p)}</i>\r\n)",
        )
        self.assertEqual(s["unresolved_call_sites"], 0)

    def test_js_inner_function_aliases_and_shadowing(self):
        _, s, c = self.analyze(
            {
                "lib.js": ("javascript", "function load(){}; module.exports={fetch:load}"),
                "main.js": (
                    "javascript",
                    """const {fetch:use} = require("./lib");
function run(){ function sub(){use()} sub(); }
function skip(use){use()}
function bad(){sub(); other.use(); /* use() */ "use()";}""",
                ),
            }
        )
        self.assertEqual(c, {("run", "run.sub"), ("run.sub", "load")})
        self.assertEqual(s["unresolved_call_sites"], 3)
        self.assertIn("shadowed", {i["reason"] for i in s["unresolved"]})

    def test_cjs_assignment_methods_and_local_class(self):
        _, s, c = self.analyze(
            {
                "a.js": ("javascript", "exports.foo = function(a){ return a }"),
                "b.js": (
                    "javascript",
                    """const z=require("./a");
class B { run(){this.load()} load(){z.foo()} }""",
                ),
            }
        )
        self.assertEqual(c, {("B.run", "B.load"), ("B.load", "foo")})
        self.assertEqual(s["unresolved_call_sites"], 0)

    def test_typescript_private_and_ambiguous_modules(self):
        _, s, c = self.analyze(
            {
                "m.ts": ("typescript", "export function run(){}; function hidden(){}"),
                "m.js": ("javascript", "export function run(){}"),
                "b.ts": (
                    "typescript",
                    "import {run} from './m'; import {hidden} from './m.ts'; const x=()=>{run(); hidden()}",
                ),
            }
        )
        self.assertFalse(c)
        self.assertEqual(s["import_problems"][0]["reason"], "ambiguous")
        self.assertEqual(s["unresolved_call_sites"], 2)

    def test_java_same_package_import_static_alias_and_overloads(self):
        _, s, c = self.analyze(
            {
                "src/ops/Util.java": (
                    "java",
                    """package ops; public class Util {
public static void run(int a){} public static void run(String a){}
public static void run(){} public static void go(){}
}""",
                ),
                "app/Main.java": (
                    "java",
                    """package app; import ops.Util; import static ops.Util.go;
class Main { static void f(){ Util.run(); Util.run(1); go(); Other.step(); } }""",
                ),
                "app/Other.java": ("java", "package app; class Other {static void step(){}}"),
            }
        )
        self.assertEqual(c, {("Main.f", "Util.run"), ("Main.f", "Util.go"), ("Main.f", "Other.step")})
        self.assertEqual([x["reason"] for x in s["unresolved"]], ["ambiguous"])

    def test_java_fields_this_and_duplicate_methods(self):
        d, s, c = self.analyze(
            {
                "App.java": (
                    "java",
                    """class One { void f(){this.g(); g();} void g(){} }
class Two { void f(){g();} void g(){} }""",
                )
            }
        )
        self.assertEqual(c, {("One.f", "One.g"), ("Two.f", "Two.g")})
        self.assertEqual(len({t["id"] for t in d["App.java"]["symbols"]}), 6)
        self.assertFalse(s["unresolved"])

    def test_go_multiple_files_same_package_and_import_alias(self):
        _, s, c = self.analyze(
            {
                "app/run.go": (
                    "go",
                    """package app
import calc "example.org/team/lib"
type Client struct{}
func (client *Client) run(){ client.open(); calc.Send(); calc.private(); local() }
""",
                ),
                "app/other.go": ("go", "package app\nfunc local(){}\nfunc (x Client) open(){}\n"),
                "lib/f.go": ("go", "package lib\nfunc Send(){}\nfunc private(){}\n"),
                "lib/f_test.go": ("go", "package lib\nfunc Send(){}\n"),
            }
        )
        self.assertEqual(c, {("Client.run", "Client.open"), ("Client.run", "Send"), ("Client.run", "local")})
        self.assertEqual(s["unresolved_call_sites"], 1)

    def test_go_default_package_name_dot_and_blank(self):
        _, s, c = self.analyze(
            {
                "app/app.go": (
                    "go",
                    """package app
import ("corp/p"; . "corp/q"; _ "corp/startup")
func run(){ service.X(); Y(); Init() }
""",
                ),
                "p/lib.go": ("go", "package service\nfunc X(){}\n"),
                "q/lib.go": ("go", "package other\nfunc Y(){}\n"),
                "startup/lib.go": ("go", "package initlib\nfunc Init(){}\n"),
            }
        )
        self.assertEqual(c, {("run", "X"), ("run", "Y")})
        self.assertEqual(s["unresolved_call_sites"], 1)

    def test_c_header_to_body_and_local_static(self):
        _, s, c = self.analyze(
            {
                "src/h.h": ("c", "int add(int a);"),
                "src/ops.c": ("c", '#include "h.h"\nint add(int x){return x+1;}'),
                "src/user.c": (
                    "c",
                    '#include "h.h"\nstatic int local(void){return add(1);} int main(void){return local();}',
                ),
                "other.c": ("c", "int add(int x){return x-1;}"),
            }
        )
        self.assertEqual(c, {("local", "add"), ("main", "local")})
        self.assertEqual(s["import_edge_count"], 2)
        self.assertFalse(s["unresolved"])

    def test_cpp_namespace_alias_using_definition_and_ambiguous_include(self):
        _, s, c = self.analyze(
            {
                "lib/ops.hpp": ("cpp", "namespace api {inline int free(int n){return n;} }"),
                "a.cpp": (
                    "cpp",
                    """#include "lib/ops.hpp"
namespace ns=api;
using api::free;
int a(){return ns::free(1);}
int b(){return free(2);}
class Box { public: int g(){return this->f();} int f(){return 1;} };""",
                ),
                "a/dupe.hpp": ("cpp", "int calc();"),
                "b/dupe.hpp": ("cpp", "int calc();"),
                "main.cpp": ("cpp", '#include "dupe.hpp"\nint main(){return calc();}'),
            }
        )
        self.assertEqual(c, {("a", "api.free"), ("b", "api.free"), ("Box.g", "Box.f")})
        self.assertEqual(s["import_problems"][0]["reason"], "ambiguous")
        self.assertEqual(s["unresolved_call_sites"], 1)

    def test_cpp_wasm_macros_preserve_ranges_and_fail_closed(self):
        for path, token, broken in _DORY_CASES:
            with self.subTest(path=path):
                raw = (Path(__file__).resolve().parents[1] / path).read_bytes()
                result = parse_file(path, "cpp", raw)
                self.assertEqual(result["parse_errors"], [])
                for symbol in result["symbols"]:
                    span = raw[symbol["byte_start"]:symbol["byte_end"]]
                    self.assertTrue(span.startswith(symbol["signature"].encode()))
                if path.endswith("messages.hpp"):
                    self.assertEqual([s["name"] for s in result["symbols"]], ["glue_msg_gdn_req", "glue_msg_gdn_res"])
                    self.assertEqual(result["calls"], [])
                else:
                    name, ref = (("load_progress", b"load_progress(progress)") if path.endswith("bridge.cpp")
                                 else ("wllama_start", b"dory::run_case(cpu.get(), slots, read, emit)"))
                    self.assertEqual([s["kind"] for s in result["symbols"] if s["name"] == name], ["function"])
                    self.assertIn(ref, [raw[c["byte_start"]:c["byte_end"]] for c in result["calls"]])
                for name, data in (("elsewhere/" + path, raw), (path, raw.replace(token, broken)),
                                   (path, raw + b"\nint broken( {\n")):
                    bad = parse_file(name, "cpp", data)
                    self.assertIn("syntax_error", bad["parse_errors"][0])
                    self.assertEqual(bad["symbols"], [])
                    self.assertEqual(bad["calls"], [])

    def test_all_grammars_fail_closed_on_syntax_error(self):
        for language in LANGUAGES:
            with self.subTest(language=language):
                d = parse_file("bad", language, "{{{{(")
                self.assertEqual(d["symbols"], [])
                self.assertIn("syntax_error", d["parse_errors"][0])

    def test_const_alias_chain_arrow_shadowing_and_cycle(self):
        _, s, c = self.analyze(
            {
                "src/ops.js": ("javascript", "export function load(){}"),
                "ui.js": (
                    "javascript",
                    """import {load} from './src/ops';
const f = load, g = f; function use(){g()}
const custom=load=>load();
const x=y, y=x; function cycle(){x()}
""",
                ),
            }
        )
        self.assertEqual(c, {("use", "load")})
        self.assertEqual({i["reason"] for i in s["unresolved"]}, {"ambiguous", "shadowed"})

    def test_go_missing_receiver_reports_problem(self):
        d = parse_file("bad.go", "go", "package bad\nfunc () Bad(){}\n")
        self.assertEqual(d["symbols"], [])
        self.assertTrue(d["parse_errors"])

    def test_cpp_class_out_of_line(self):
        _, s, c = self.analyze(
            {
                "box.cpp": (
                    "cpp",
                    "class Box {public: int run(); int f(){return 1;} }; int Box::run(){return this->f();}",
                )
            }
        )
        self.assertEqual(c, {("Box.run", "Box.f")})
        self.assertEqual(s["unresolved_call_sites"], 0)
