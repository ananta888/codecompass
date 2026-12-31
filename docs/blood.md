# Blood specifications in CodeCompass

For source-bound RAG selection, bounded CLI/API tests, MCP opt-in and pinned
native comparison, see the [agent workflow](blood-agent.md).

## Install

The optional binding uses the official [anomalyco/tree-sitter-blood mirror](https://github.com/anomalyco/tree-sitter-blood/tree/53868306130cb4039580b2d12bf9d57684f93ab8)
at `53868306130cb4039580b2d12bf9d57684f93ab8` (MIT, copyright 2026 Anomaly,
[license](../native/blood/LICENSE)). The mirror ships C sources. The small
[CPython binding](../native/blood/setup.py) checks SHA-256 for the generated
parser, external scanner and header before compiling their bytes. Use a C
compiler, CPython 3.11+ with development headers and an activated virtual environment.
Run from the CodeCompass checkout. An existing pinned checkout with LF line endings
can replace the first two commands.

```sh
git clone --no-checkout https://github.com/anomalyco/tree-sitter-blood.git ../tree-sitter-blood
git -C ../tree-sitter-blood -c core.autocrlf=false checkout --detach 53868306130cb4039580b2d12bf9d57684f93ab8
export BLOOD_GRAMMAR="$(cd ../tree-sitter-blood && pwd)"
python -m pip install '.[blood]' ./native/blood
python -m pip install '.[blood-tests]'  # optional Hypothesis and CrossHair
```

No grammar download, source compilation, provider or compiler invocation occurs during indexing.
Missing or mismatched bindings and syntax recovery produce parse errors and no symbols
for the affected file. With `--strict` these give a nonzero exit.

## Inspect a repository

```sh
codecompass index --repo examples/blood --index /tmp/sample-graph.json --strict
codecompass query --repo examples/blood --index /tmp/sample-graph.json --question clip
codecompass quality --repo examples/blood --index /tmp/sample-graph.json
```

A symbol ID includes the file, starting UTF-8 byte and qualified name. Use
`codecompass node --node-id ID` with the same repository and index to see
`source_record.attributes`. Spans use one-based inclusive lines and zero-based
half-open UTF-8 byte ranges, including original CRLF bytes. Namespace changes
apply to following definitions. Calls, including unresolved calls, retain their
source locations. Unique visible name matches produce heuristic
`calls_probable_target` edges. There is no receiver type or package inference.
`declared_needs`, `declared_fails` and the four `declares_*` clause edges are
declarations only. The JSON cache binds unlinked facts to path, bytes, parser
version and grammar revision. Every index run relinks them against the current tree.

## Translate one specification

```sh
bundle="$(mktemp -d)/clip"
codecompass blood --repo examples/blood --source clip.blood --out "$bundle" --test
codecompass node --repo "$bundle/sources" --index "$bundle/graph.json" --node-id receipt:blood
codecompass node --repo "$bundle/sources" --index "$bundle/graph.json" --node-id receipt:python
```

Use a new output directory outside the repository. The command copies only the
selected unit to `sources/spec.blood`, writes `sources/translation.py`,
`map.json`, `graph.json` and finally `receipt.json`. Treat a directory without
the receipt as incomplete. The graph uses the existing Python AST indexer,
links the function pair by `translated_to`, stores the map in `transform_artifacts`
and attaches two `checked_by` edges. The map covers the function, parameters,
contract guards and body. A nested expression shares its body line. Compare
the recorded SHA-256 values before relying on an artifact after edits. These
are reproducibility records, not signed attestations. Ordinary indexing never
imports receipts from a repository.

### Accepted subset

[Blood language reference](https://github.com/anomalyco/blood/blob/506c206d240171d3c4a573197f9533a481c4aa3e/skills/blood/references/language.md)
and [trap reference](https://github.com/anomalyco/blood/blob/506c206d240171d3c4a573197f9533a481c4aa3e/docs/guide/traps.md)
are the semantic baseline. Python is useful for the first backend because
CodeCompass already indexes its functions, Hypothesis can sample full-width
inputs, and CrossHair understands PEP 316. Python integers require explicit
checks to preserve Blood traps.

- One simple namespace and one public free function, one or two distinct
  immutable `i64` or `bool` parameters, explicit scalar result and a
  single-expression block. Simple lower-case ASCII identifiers only.
  Limit 64 KiB and 400 named syntax nodes. Line comments may occur between items.
- Variables, decimal literals through 2^63-1, booleans, grouping, comparisons,
  short-circuit `&&`, `||`, `!` and complete expression-valued `if/else`.
  Integer operations `+`, `-`, `*` and unary negation check **every**
  intermediate for signed 64-bit overflow. Operations on integer literals alone
  are refused. Out-of-range inputs raise `OverflowError`. Booleans and integers
  are distinct, including on entry from Python.
- Optional `requires condition` followed by optional `ensures { r => condition }`.
  Conditions must be pure booleans. Arithmetic in contracts is excluded.
  Entry failure raises `ValueError("requires_violation")`, exit failure raises
  `AssertionError("ensures_violation")`. Explicit guards survive `python -O`.
  Overflow raises `OverflowError("integer_overflow")`.
- Calls, effects, failure sets, `fail`, attributes including wrapping arithmetic,
  division, remainder, floats, generics, mutation, extra items and unsupported
  AST forms reject the entire unit before execution. The subset checker is
  independent of the official compiler. It cannot certify general Blood validity.

### Evidence and execution

Without flags the command only translates and indexes. `--test` runs the
closed generated Python template on a Cartesian boundary grid in a fresh
directory with `python -I -S` and a timeout. `--hypothesis` adds deterministic
vectors. Every argument, result or trap is recorded. No returning cases or a
violated postcondition causes a nonzero exit. `--crosshair` runs the generated
PEP 316 contract under isolated Python and requires CrossHair installed in that
interpreter's environment. These are checks of generated code. A lack of
counterexamples does not establish equivalence.

For a reviewed Linux Blood executable, supply its independently checked digest.
The toolchain and its adjacent `std-store` must be trusted. Linux user namespaces,
`/usr/bin/bwrap` and `/usr/bin/prlimit` are required.

```sh
codecompass blood --repo examples/blood --source clip.blood --out "$(mktemp -d)/checked" \
  --compiler "$BLOOD_COMPILER" --compiler-sha256 "$BLOOD_SHA256" --test
```

The runner stages only the selected pure unit and a generated minimal package.
It uses a fresh writable store for `--json check`, then `--read-only-store`
for `map --sig` and `show`. All commands use `--frozen`, a network namespace,
a read-only source tree, bounded resources and an empty environment with a
private HOME and system PATH. With tests enabled, a generated Blood test
asserts the returning Python cases under `test --engine vm` using the temporary
store. Traps are excluded from the differential count. A failed command
aborts publication. There is no unsandboxed fallback.

The [upstream testing guide](https://github.com/anomalyco/blood/blob/506c206d240171d3c4a573197f9533a481c4aa3e/docs/guide/testing.md)
describes `pkg/verify` as a library. Only pass `--verify` for an installation
that also implements a `verify` verb. Its exit code and output hash are recorded
without interpreting its proof scope. A successful compiler check records
`compiler_checked`. Contracts are runtime checks. Neither the specification nor
the translation gets a formal proof label from command success, samples or model text.

Run `python -m unittest tests.test_blood_index tests.test_blood_python`.
The official differential test requires both environment variables above.
See the [plan and remaining work](blood-plan.md).
