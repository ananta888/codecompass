"""Optional, local runners for generated code. No user expressions are executed."""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from .verify_model import HIGH, LOW, evaluate


def run(argv, folder, timeout=20):
    completed = subprocess.run(
        argv, cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout, text=True, check=False
    )
    return completed.returncode, completed.stdout


def render(parts, language):
    lines = []
    for row in parts:
        value = row.value.render()
        if language == "lean":
            lines.append(f"if {row.condition(True)} then {value} else " if row.op else value)
        elif language == "py":
            lines.append(("    if " + row.condition() + ":\n        " if row.op else "    ") + "return " + value + "\n")
        else:
            lines.append((f"if ({row.condition()}) " if row.op else "") + f"return {value};\n")
    return "".join(lines)


def lean_source(bounds, parts, spec, c_int):
    a, b = bounds
    claim = "candidate x = expected x"
    if c_int:
        claim += f" ∧ ({LOW}) ≤ candidate x ∧ candidate x ≤ {HIGH}"
    return (
        f"def candidate (x : Int) : Int := {render(parts, 'lean')}\n"
        f"def expected (x : Int) : Int := {render(spec, 'lean')}\n"
        f"theorem verified (x : Int) (lo : ({a}) ≤ x) (hi : x ≤ ({b})) : {claim} := by\n"
        "  unfold candidate expected\n  repeat' split\n  all_goals omega\n#print axioms verified\n"
    )


def lean(folder, bounds, parts, spec, c_int):
    source = lean_source(bounds, parts, spec, c_int)
    (folder / "Proof.lean").write_text(source, encoding="utf-8")
    code, log = run(["lean", "Proof.lean"], folder, 45)
    m = re.search(r"verified' depends on axioms: \[(.*?)\]", log)
    safe = bool(m and set(m[1].split(", ")) <= {"propext", "Classical.choice", "Quot.sound"})
    safe = safe or "'verified' does not depend on any axioms" in log
    return {"status": "proved_model" if not code and safe else "unproved", "source": source, "output": log[-900:]}


def crosshair(folder, bounds, parts, spec):
    src = (
        "def expected(x: int) -> int:\n" + render(spec, "py") + "\n"
        'def candidate(x: int) -> int:\n    """\n'
        f"    pre: {bounds[0]} <= x <= {bounds[1]}\n"
        '    post: __return__ == expected(x)\n    """\n' + render(parts, "py")
    )
    (folder / "case.py").write_text(src, encoding="utf-8")
    code, log = run(
        [sys.executable, "-m", "crosshair", "check", "case.py", "--report_all", "--per_condition_timeout", "4"], folder
    )
    status = (
        "counterexample"
        if code == 1 and "false when calling" in log
        else ("checked" if not code and "Confirmed over all paths" in log else "unknown")
    )
    return {"status": status, "output": log[-800:], "source": src}


def hypothesis(bounds, parts, spec):
    from hypothesis import given, settings
    from hypothesis import strategies as st

    seen = set()

    @settings(max_examples=100, derandomize=True, database=None, deadline=None)
    @given(st.integers(*bounds))
    def probe(x):
        seen.add(x)
        assert evaluate(parts, x) == evaluate(spec, x)

    try:
        probe()
    except AssertionError:
        return {"status": "counterexample", "inputs": sorted(seen)}
    return {"status": "tested", "inputs": sorted(seen)}


def klee(folder, bounds, parts, spec):
    # Widen operands so a signed overflow can be reported before a narrowing cast.
    src = (
        '#include <klee/klee.h>\n_Static_assert(sizeof(int)==4, "int32 required");\n'
        "long long candidate(long long x){" + render(parts, "c") + "}\n"
        "long long expected(long long x){" + render(spec, "c") + "}\n"
        'int main(void){int x; klee_make_symbolic(&x,sizeof(x),"x");\n'
        f"klee_assume(x >= ({bounds[0]})); klee_assume(x <= ({bounds[1]}));\n"
        "long long y=candidate(x);\n"
        f"klee_assert(y >= ({LOW})); klee_assert(y <= {HIGH});\n"
        "klee_assert(y==expected(x)); return 0;}\n"
    )
    (folder / "case.c").write_text(src, encoding="utf-8")
    code, log = run(
        ["clang", "-O0", "-Xclang", "-disable-O0-optnone", "-emit-llvm", "-c", "case.c", "-o", "case.bc"], folder
    )
    if code:
        return {"status": "error", "output": log[-900:]}
    code, log = run(["klee", "--solver-backend=z3", "--max-time=12s", "--output-dir=out", "case.bc"], folder, 25)
    samples = []
    for file in sorted((folder / "out").glob("*.ktest")):
        rc, text = run(["ktest-tool", str(file)], folder, 4)
        match = re.search(r"object 0: int\s*:\s*(-?\d+)", text)
        if rc or not match:
            return {"status": "error", "output": "ktest-tool could not decode x"}
        samples.append(int(match[1]))
    errors = [p.name for p in (folder / "out").glob("*.err")]
    ok = not code and samples and "partially completed paths = 0" in log and not errors
    status = "tested" if ok else "unknown"
    if any(p.endswith(".assert.err") for p in errors):
        status = "counterexample"
    return {"status": status, "inputs": sorted(set(samples)), "source": src, "errors": errors, "output": log[-650:]}


def replay(folder, parts, suffix, inputs):
    # Only emit canonical syntax from the closed IR. Never run the submitted file.
    if suffix == ".py":
        source = "def candidate(x):\n" + render(parts, "py") + f"print([candidate(i) for i in {inputs}])"
        program = [sys.executable, "-I", "-c", source]
    elif suffix == ".js":
        source = (
            "function candidate(x){"
            + render(parts, "js")
            + "}\nconsole.log(JSON.stringify("
            + json.dumps(inputs)
            + ".map(candidate)))"
        )
        program = ["node", "-e", source]
    else:
        source = (
            '#include <stdio.h>\n_Static_assert(sizeof(int)==4,"int32 required");\nint candidate(int x){'
            + render(parts, "c")
            + "}\nint main(void){\n"
            + "".join(f'printf("%d\\n", candidate({x}));\n' for x in inputs)
            + "return 0;}\n"
        )
        (folder / "native.c").write_text(source, encoding="utf-8")
        code, log = run(["cc", "-std=c11", "-O0", "-ftrapv", "native.c", "-o", "native"], folder)
        if code:
            return {"status": "error", "output": log[-800:]}
        program = [str(folder / "native")]
    code, out = run(program, folder)
    if code:
        return {"status": "error", "output": out[-800:]}
    actual = [int(t) for t in out.splitlines()] if suffix == ".c" else json.loads(out)
    matches = actual == [evaluate(parts, x) for x in inputs]
    return {"status": "matched" if matches else "mismatch", "samples": len(inputs)}


def check(tool, bounds, parts, spec, suffix, inputs):
    try:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            if tool == "lean":
                return lean(d, bounds, parts, spec, suffix == ".c")
            if tool == "crosshair":
                return crosshair(d, bounds, parts, spec)
            if tool == "hypothesis":
                return hypothesis(bounds, parts, spec)
            if tool == "klee":
                return klee(d, bounds, parts, spec)
            if tool == "replay":
                return replay(d, parts, suffix, inputs)
            raise ValueError("unsupported tool")
    except FileNotFoundError as e:
        return {"status": "unavailable", "message": str(e)}
    except ImportError as e:
        return {"status": "unavailable", "message": str(e)}
    except subprocess.TimeoutExpired:
        return {"status": "timeout"}
    except (OSError, ValueError) as e:
        return {"status": "error", "message": str(e)[:300]}
