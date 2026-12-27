# Contract checks for Python, C and JavaScript

CodeCompass translates a small shared integer subset to ordered guards and return
expressions. It generates path constraints, portable regression vectors and
optional proof obligations. The default repository scanner and MCP service keep
their standard-library-only setup. Verification runs locally through the CLI.

## Run the example

From a checkout, use Python 3.11 or newer. Install the optional Python tools
in a virtual environment. For Z3 alone, install only z3-solver.

```sh
python -m pip install z3-solver hypothesis crosshair-tool
mkdir -p /tmp/cc-demo
cd /tmp/cc-demo
printf '%s\n' 'int magnitude(int x){ if(x < 0) return -x; return x; }' > sample.c
printf '%s\n' 'function magnitude(x){ if(x < 0) return -x; return x; }' > sample.js
printf '%s\n' 'def magnitude(x: int) -> int:' '    if x < 0: return x' '    return x' > bug.py
cat > contract.json <<'JSON'
{
  "version": 1,
  "requires": [-100, 100],
  "ensures": [
    {"when": "x >= 0", "result": "x"},
    {"when": null, "result": "-x"}
  ]
}
JSON
cd -
d=/tmp/cc-demo
python -m codecompass_slice verify "$d/bug.py" --draft
python -m codecompass_slice verify "$d/bug.py" "$d/contract.json" --suggest \
  --tests "$d/tests.json" --graph "$d/evidence.json" --pretty
```

The last command should exit 1. Negative inputs expose the bug. A suggested
replacement is reported separately. It never changes the original verdict
or writes a patch. Review the generated function before use. The name
candidate is a placeholder for the normalized function.

```sh
python -m codecompass_slice node --repo "$d" --index "$d/evidence.json" --node-id subject
python -m codecompass_slice neighborhood --repo "$d" --index "$d/evidence.json" \
  --node-id solver --direction outgoing --depth 2
python -m codecompass_slice verify "$d/sample.js" "$d/contract.json" --regressions "$d/tests.json" --tools replay
python -m codecompass_slice verify "$d/sample.c" "$d/contract.json" \
  --tools hypothesis crosshair klee lean replay --pretty
```

## Input contract

Supply a single pure function with one parameter named x, up to 16 return
paths including the last unconditional return, and at most 16 KiB of ASCII
source. Python accepts if/elif/else with simple returns and optional int
annotations. In C and JavaScript use the signatures above, consecutive
guarded returns, decimal integers and explicit semicolons. Use comparisons
of x with a signed integer using <, <=, >, >=, == or !=. Return x, -x, a
literal, x + n or x - n for nonnegative n at most 2147483647.

The domain is an inclusive, nonempty signed 32-bit interval. The first true
guard wins. The final null guard is mandatory. The same ordered semantics
apply to the postconditions. Arithmetic in the model uses mathematical
integers. C checks the return range separately for signed 32-bit int, and
replay is skipped if overflow remains possible. All modeled JS results fall
inside the exact integer range of Number. Signed zero is identified with zero.
The adapter assumes valid source for the intended language. It does not
type-check full programs or model floats, heap, loops, exceptions, concurrency,
modules, external calls or machine instructions. Unsupported syntax fails closed.

A draft describes observed behavior. An agent should compare it against
independent requirements and supply only a reviewed proposal as contract.json.
Using the draft as its own oracle can certify a defect. The checker has no
model-provider dependency. Ananta or another agent can provide a candidate,
read the JSON report and retry with the **same contract hash**. Compare the
source hash before reusing evidence. A one-edit search considers return
expressions from the contract, comparison operators and thresholds. It filters
on the original examples and checks a candidate again using every requested
backend. A failed candidate or exhausted search gives no repair guarantee.

## Reading the evidence

- Z3 asks whether each exit is reachable and whether a violating input exists.
  The timeout is per query in milliseconds. Each check records sat, unsat or
  unknown. Unsatisfiable violation queries support the restricted model only.
- Hypothesis supplies up to 100 generated examples before shrinking. CrossHair
  checks generated Python postconditions. A timeout or inconclusive result
  prevents acceptance when that backend was requested.
- KLEE needs compatible clang, LLVM, klee, klee/klee.h and ktest-tool. Make
  the include directory available via CPATH if needed. The generated C harness
  uses widened arithmetic and assertions on the result. KLEE witnesses are
  decoded and merged into the regression set.
- Lean 4 checks the emitted Int theorem with omega. The checker requires
  a successful exit and checks the reported axioms. The report includes the
  full proof source. This verifies the modeled function under the contract.
  Parser correctness and preservation by the compiler remain assumptions.
- Replay requires the current Python, Node.js or a GCC-compatible cc depending
  on input. It compares generated canonical code against the model on the
  selected inputs. Matching the model can coexist with a contract violation.
  Only repository-owned fixtures are executed directly by the integration tests.
- The standalone evidence index connects subject, contract, solver, paths,
  tool outcomes and witnesses. Inspect it using the existing node command or
  codecompass.node in MCP. The full report is authoritative. The graph contains
  bounded summaries. Choose new output paths outside your repository index.

Use trusted local tool installations. Temporary directories and timeouts are
operational controls. They do not provide isolation against a malicious toolchain.
No input file is imported or executed by the verification CLI. Requested tools
are optional at installation time and required at run time. The CLI returns
0 for a successful check or a generated draft, 1 for an unsuccessful check or
input error, and 2 for invalid arguments. Check the schema and accepted flag
before treating any output as verification evidence.

## Reproduction and limits

```sh
CC_VERIFY_ALL=1 python scripts/run_tests.py
python scripts/check_slice_boundaries.py
```

Set ANANTA_ROOT to a matching checkout to run the optional parity check.
Reference environment for the full run used Python 3.12.16, z3-solver 5.5.0.0,
Hypothesis 6.179.0, crosshair-tool 0.0.118, KLEE 3.3, LLVM/Clang 19.1.7,
Lean 4.19.0, GCC 14 and Node.js 24.24.0. The independent native fixture test
covers 201 inputs per language. The mutation test flips the negative branch
of absolute value. Holding the contract fixed makes the failure observable.
These small tests do not establish coverage of arbitrary programs.

[Task track and acceptance evidence](todo.cross-language-verification.json)
