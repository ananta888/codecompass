# CodeCompass

[Interaktive 3D-Projektkarte mit Angular, Zeta-Fläche und lokalem Qwen-Chat](viewer/README.md)

[7.088 Lean-Sätze auf Deutsch mit Quellen und Lernaufgaben](docs/lean-complete.md)

Graph intelligence for code repositories: a shared, dependency-free graph
kernel (L1), the first vertical slice (repository scan → graph index →
ranked evidence), a stdlib MCP server, and a CLI — all standalone-runnable
and consumable as a git submodule.

[Lean proof chains, evidence cards and small-model prompts](docs/lean-context.md)

[Hierarchical Lean evidence, recursive Qwen selection and formal checks](docs/lean-recursive.md)

## Isolated Qwen roles for Lean

[12 deutsche Lektionen](docs/lean-lessons.md) · [Models and adapters](docs/lean-modelle.md) · [New three-way review trial](docs/lean-review-results.md) · [Experimental overlays](docs/lean-overlays.md) · [Causal training](docs/lean-causal-lora.md) · [Work plan](docs/lean-workplan.md) · [XERJ trial](docs/xerj-lean.md)

[Qwen and Dory 2.0 setup](docs/lean-dory.md) · [Paired Lean results](docs/lean-dory-results.md)

Experimental. Both [Qwen runs](docs/lean-roles-results.md) abstained on all twelve questions.
The [control tests](docs/lean-roles-results.md#controls) examine whether reviewer votes track evidence.

Use the [role harness setup](docs/lean-roles.md) with a dedicated local
llama.cpp server. The planner, creator, critic, verifier and finalizer
share model weights. Each role has a separate slot, prompt, temperature
and retrieval settings. Rejected drafts can be revised once by default.
The shared feedback journal carries reason codes and source IDs. Optional
private memory stays scoped to one role and source snapshot. The harness
clears slot state. Keep other clients off this server. Lean checks the evidence graph. Generated explanations
can still contain mathematical errors.

```sh
codecompass mini --roles --repo "$SRC" --index /tmp/lean-index.json \
  --server http://127.0.0.1:18755 --question "Explain riemannZeta_eq_zero_re."
```

For role overrides, pass `--role-config roles.json` (implies `--roles`).
Omitted fields use the role defaults. For example, this file configures
only the creator and critic.

```json
{
  "creator": {"temperature": 0.6, "ncm": "auto", "rlm": "native"},
  "critic": {"temperature": 0, "ncm": "native", "rlm": "native", "depth": 2, "budget": 5}
}
```

For MCP, the operator sets `CODECOMPASS_ROLE_SERVER` to the dedicated
loopback URL and optionally `CODECOMPASS_ROLE_CONFIG` to the trusted
JSON file. Call `codecompass.query` with `lean_roles: true`, `repo_path`,
`index_path`, `question` and an optional `limit` (default 5). This sends
source excerpts to the configured model. The existing `lean_mini` mode
keeps its own server setting and global `ncm` option.

[Thinking budgets](docs/lean-roles.md#thinking-budget) are independent per role.
The [training guide](docs/lean-roles.md#teacher-student-and-per-role-lora)
covers opt-in traces, reviewed examples, offline Qwen3 student training and
per-request LoRA routing. Training data capture is disabled by default.

## Multilingual semantic search

Use the [local MiniLM setup](docs/semantic-search.md) for CPU embeddings.
The default installation also supports [mathematical concepts](docs/concepts.md)
and [Lean graph evidence](docs/graph-evidence.md) without a named starting symbol.
The CLI and MCP share this search path. See the [248-query comparison](docs/lean-comparison.md)
for results, limitations and reproduction.

## Semantic analysis across languages

```sh
python -m pip install '.[adapters]'
codecompass index --repo examples/polyglot --index /tmp/orders.json --strict
codecompass quality --repo examples/polyglot --index /tmp/orders.json --pretty
codecompass neighborhood --repo examples/polyglot --index /tmp/orders.json \
  --node-id 'typescript:client.ts:7::listOrders' --direction outgoing --depth 2 \
  --edge-type http_calls --edge-type bridge_calls
```

The [static example](examples/polyglot) connects TypeScript → Python → C. No source
code is executed. A literal same-origin `fetch` or Axios request and a unique
matching Python route decorator suggest an `http_calls` edge. Matching uses HTTP
method and path, ignoring query and fragment. Dynamic URLs, proxies, router
prefixes and deployment configuration are outside this model. Fetch options
are supported only for a simple literal method. Review the heuristic and line
numbers before relying on an inferred link.

For native bindings, RPC or other interfaces, use the example's
[codecompass.bridges.json](examples/polyglot/codecompass.bridges.json) at the
indexed root. Each endpoint requires a repository-relative file and exact
qualified symbol. A `bridge_calls` edge records the declaration, without
verifying runtime behavior. Ambiguous routes and invalid bindings fail strict
mode. External calls can remain unresolved. Resolution of a native symbol
such as `fetch` and resolution of its HTTP destination are counted separately.

Python and Lean work without extra packages. The [adapters](docs/adapters.md)
cover JS/JSX, TS/TSX, Java, Go, C and C++. Each run hashes all included sources,
reuses unchanged parses and relinks the graph. Use `--full` for a fresh parse.
The [optional Blood adapter](docs/blood.md) indexes declarations and contracts.
`codecompass blood` lowers a small pure subset to Python and writes a separate evidence graph.
See [incremental indexing](docs/incremental.md) and [quality checks](docs/quality.md)
for cache behavior, automatic diagnostics and labeled retrieval evaluation.
MCP exposes the same graph through `codecompass.neighborhood` and
`codecompass.quality`.

## Repository retrieval update

Rebuild existing indexes once to include per-file SHA-256 digests. The CLI and MCP query service
now rank symbol and path candidates before applying the file limit and reject stale snippets.
See the [comparison on CodeCompass and Python](docs/core-benchmark.md) for reproduction,
measurements and remaining failure modes.

## Cross-language verification

Check small integer functions in Python, C and JavaScript against a reviewed
JSON contract. The [walkthrough](docs/verification.md) covers symbolic paths,
regression vectors, repair proposals and Lean proofs for the normalized model.
The [task track](docs/todo.cross-language-verification.json) records scope,
dependencies, acceptance checks and evidence.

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
The optional --check flag requires a positive macro recall gain from the
production Lean evidence ranker compared to the lexical baseline.

### Reference run on 794 files and 10,246 declarations

| Retrieval method | Mean recall at 5 | Complete | Extra recall at 5 | Extra complete |
| --- | ---: | ---: | ---: | ---: |
| BM25 and exact symbol lookup | 31.25% | 0/8 | 29.17% | 0/4 |
| BM25 with reference expansion | 92.71% | 6/8 | 81.25% | 2/4 |
| CodeCompass lean_evidence | 100% | 8/8 | 100% | 4/4 |

Run with --extra for the separate four transfer questions. The earlier graph
run at commit 296aa84 reached 88.54% on the original eight questions. The
indexer now recognizes intermediate members of chained Lean references.
For example, D.some_lemma.elim can lead to the declaration of some_lemma.

The three arms receive the same named-symbol questions and up to five
declarations. The benchmark scores declaration IDs and supplies the same
excerpt format to the generation stage, capped at 40 lines and 2,000 characters
per declaration. Recall includes the named starting symbol. The graph baseline
expands the first lexical result over two hops. The production ranker also
appears in CLI and MCP query responses under lean_evidence. It prefers a
unique explicit name and ranks nearby references by use count, symbol kind,
position in the body and question overlap. The via field identifies the parent.
These are heuristic references, not verified Lean dependencies.

The eight original questions informed development. All twelve are small,
hand-selected questions from one corpus. These results measure the retrieval
of targeted declarations only. Generalization and model answer quality require
additional evaluation.

### AI task and acceptance criteria

Generate matched inputs without target lists, scores or method labels.

```sh
python scripts/riemann_rag.py "$src" --blind bm25 > lexical.json
python scripts/riemann_rag.py "$src" --blind evidence > expanded.json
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
| `codecompass_mcp/` | Pure stdio MCP adapter (JSON-RPC 2.0, protocol `2024-11-05`) exposing `codecompass.health/index/query/node/neighborhood/quality/architecture`. |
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
