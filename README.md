# CodeCompass

Graph intelligence for code repositories: a shared, dependency-free graph
kernel (L1), the first vertical slice (repository scan → graph index →
ranked evidence), a stdlib MCP server, and a CLI — all standalone-runnable
and consumable as a git submodule.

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
