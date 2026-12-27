# CodeCompass

Graph intelligence for code repositories: a shared, dependency-free graph
kernel (L1), the first vertical slice (repository scan → graph index →
ranked evidence), a stdlib MCP server, and a CLI — all standalone-runnable
and consumable as a git submodule.

## RAG challenge 01 · Simplifying the Lean proof of the Riemann hypothesis

Can an assistant explain the argument in fewer steps while preserving the
hypotheses and citing the lemmas it relies on? The first CodeCompass stress
test uses the [compact Lean development by Luke Sernau and collaborators](https://github.com/lsernau/grh-lean/tree/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact)
based on the work of Levent Alpöge and Claude. The Apache-2.0 corpus stays
upstream. The [benchmark](scripts/riemann_rag.py) pins the revision and verifies
the source manifest. No Lean execution, model credentials or network calls
are needed after checkout.

### Reproduce the retrieval test

Run from the CodeCompass root with Python 3.11+ and Git. Keep the corpus
outside this checkout.

```sh
git clone https://github.com/lsernau/grh-lean.git ../grh-lean
git -C ../grh-lean checkout --detach 72fead102f663d5c7a407964a13dc0cf9d977207
src=../grh-lean/grh-compact/src
python scripts/riemann_rag.py "$src" --check > results.json
```

The report includes the questions, expected declarations, retrieved excerpts,
source IDs and misses. A failed manifest check rejects a changed corpus.
The optional --check flag requires a positive macro recall gain.

### Reference run on 794 files and 10,246 declarations

| Retrieval method | Mean recall at 5 | All target declarations found |
| --- | ---: | ---: |
| BM25 with exact symbol lookup | 31.25% | 0/8 |
| Same lookup and BM25 plus CodeCompass references | 88.54% | 5/8 |

Both arms receive the same eight named-symbol questions, the same passages
(up to 40 lines and 2,000 characters each) and five slots. Each passage starts
at a recognized declaration and stops before the next recognized declaration
or at the cap. The graph arm keeps the top lexical hit and reranks candidates
with a two-hop bonus for outgoing references, favoring lemmas and theorems.
Recall is the fraction of target declaration IDs present, averaged over cases.
The hand-selected targets include the starting symbol. This is a development
set tailored to dependency questions. It measures evidence retrieval only.
It does not establish improved model answers, proof correctness or performance
on unrelated queries. The expansion lives in the benchmark script.

For example, the graph retrieves both New.grh and New.zeta_zeros_on_line
for riemannHypothesis. Three cases still miss evidence. The window argument
misses exists_data, the geometric comparison misses Data.exists_family_covolumeSq_le,
and the analytic criterion misses exists_entireL_quadTwist_ne_zero.

### AI task and acceptance criteria

Generate matched inputs without target lists, scores or method labels.

```sh
python scripts/riemann_rag.py "$src" --blind bm25 > lexical.json
python scripts/riemann_rag.py "$src" --blind graph > expanded.json
```

Give the same model each question separately with its five excerpts, in a
fresh context and with identical generation settings. Randomize the order for
review. Use this instruction in both runs.

> Explain the requested step in at most 120 words. Cite source IDs for every
> premise. Keep essential hypotheses, distinguish aliases from new reasoning,
> and identify any missing evidence. Do not silently assume the conclusion.

Score one point each for correct reasoning, preserved hypotheses, supported
citations and staying within the length limit. Record unsupported claims
separately. This generation stage has no measured score yet.

The final challenge is to shorten the formal development while retaining
the five original statements. Compare changed source lines and dependencies,
build in the pinned Lean environment, check axioms and run the upstream
statement comparator. Reject placeholders, extra axioms, weakened conclusions
and moving the same work to another file. A shorter explanation alone does
not pass the formal challenge.

## Layout

| Path | Role |
|------|------|
| `ananta_codecompass/` | L1 graph kernel: deterministic graph store, output-record assembler, traversal, architecture queries, source ranking. Byte-parity with the Ananta upstream while Ananta remains upstream (see `docs/submodule-integration.md`). |
| `ananta_contracts/` | Vendored minimal subset of the shared contracts (graph limits, semantic partitions). |
| `codecompass_slice/` | The vertical slice: `manifest` (repository snapshot + content hash) → `python_symbols` (AST symbol/call model) → `records` (kernel output records) → `indexer` (graph artifact) → `query_service` (ranked query, node, neighborhood, architecture) → `cli`. |
| `codecompass_mcp/` | Pure stdio MCP adapter (JSON-RPC 2.0, protocol `2024-11-05`) exposing `codecompass.health/index/query/node/architecture`. |
| `scripts/` | `run_tests.py` (stdlib unittest runner), `check_slice_boundaries.py` (boundary + kernel-parity gate), `sync_kernel_from_ananta.py` (transition sync tool). |
| `skills/codecompass/` | Agent skill (SKILL.md) describing when/how to use the slice. |
| `docs/` | `submodule-integration.md` (submodule + standalone modes, kernel parity) and `client-setup.md` (MCP client configuration, CLI, Ananta host mode). |
| `reports/` | Gate artifacts: `slice-boundary-baseline.txt` (documented boundary exceptions) and task completion reports. |
| `tests/` | Fully headless, stdlib-only test suite + deterministic fixture repository. |

## Quickstart (stdlib only, Python ≥ 3.11)

```sh
# index the bundled fixture repository
python3 -m codecompass_slice index --repo tests/fixtures/sample_repo --index /tmp/cc-index.json --pretty

# rank files for a question (bounded evidence snippets + relations)
python3 -m codecompass_slice query --repo tests/fixtures/sample_repo --index /tmp/cc-index.json \
    --question "Calculator add multiply" --pretty

# node lookup and bounded neighborhood
python3 -m codecompass_slice node --repo tests/fixtures/sample_repo --index /tmp/cc-index.json \
    --node-id "py:samplecalc/core.py::Calculator" --pretty
python3 -m codecompass_slice neighborhood --repo tests/fixtures/sample_repo --index /tmp/cc-index.json \
    --node-id "py:samplecalc/core.py::Calculator" --direction outgoing --depth 2 --pretty

# MCP over stdio (one JSON-RPC message per line)
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' \
    '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' | python3 -m codecompass_mcp
```

For connecting MCP clients (Claude Desktop / Cursor style `mcpServers`
configuration), the CLI as a client surface and Ananta host mode, see
`docs/client-setup.md`.

## Development

```sh
python3 scripts/run_tests.py            # full test suite (stdlib unittest, pytest-compatible)
python3 scripts/check_slice_boundaries.py   # layer separation + kernel parity gate
make test / make boundaries / make demo / make clean   # see Makefile
```

Tests are fully headless and self-contained: no network, no pinned host
dependencies, no interactive gates. The fixture repository
(`tests/fixtures/sample_repo/`) is deterministic; ground-truth counts are
pinned in `tests/support.py`.

## Architecture rules

- The slice and the MCP adapter never import Ananta hub (`agent.*`) or
  worker (`worker.*`) code, nor web frameworks. Optional host integrations
  stay inside `try`/`except` and degrade gracefully standalone.
- `scripts/check_slice_boundaries.py` enforces the rule plus byte parity of
  the vendored kernel against a discoverable Ananta tree; reviewed
  exceptions live in `reports/slice-boundary-baseline.txt` (ratcheted:
  stale entries fail the gate).
- All slice artifacts are deterministic: same tree → same manifest hash →
  byte-identical graph artifact.

## License

AGPL-3.0-or-later, dual-licensed with separate commercial terms.

- `LICENSE` — license notice (SPDX: `AGPL-3.0-or-later`)
- `LICENSE.en.md` / `LICENSE.de.md` — licensing overviews (English/Deutsch)
- `COMMERCIAL-LICENSE.en.md` / `COMMERCIAL-LICENSE.de.md` — commercial licensing terms

## Lean 4 navigation

The standard indexer also handles Lean source files in Python or Lean projects.
Point it at the Lean source root to keep module paths short and unambiguous.
Use an index path outside that root. For example, with grh-compact:

```sh
python3 -m codecompass_slice index --repo grh-compact/src --index /tmp/lean.json
python3 -m codecompass_slice query --repo grh-compact/src --index /tmp/lean.json \
  --question riemannHypothesis --pretty
python3 -m codecompass_slice neighborhood --repo grh-compact/src --index /tmp/lean.json \
  --node-id 'lean:Main.lean:4::riemannHypothesis' --direction outgoing --depth 2 --pretty
```

Use the node IDs returned by the query for your revision. The indexer skips
.lake directories and records local imports with unique path suffixes.
The summary includes lean_module_count, lean_symbol_count and lean_reference_count.
Symbols include named theorems, lemmas, definitions, structures and inductives.
Each declaration has a searchable source location. The CLI and MCP share this index.

The references edges are heuristic navigation hints. The scanner matches names
in earlier declarations and transitively imported modules. It skips ambiguous
matches and unqualified names shorter than five characters. It does not expand
namespaces, notation, tactics or implicit arguments. Local bindings can cause
false hits. An absent edge does not establish that a lemma is unused.
No Lean installation is needed. Use Lean itself for proof checking.
