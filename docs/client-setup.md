# Client setup (CodeCompass)

How to connect clients to CodeCompass: MCP clients over stdio, the CLI as a
direct client surface, and the Ananta host repository consuming this
repository as a submodule. Everything below is stdlib-only and fully
headless — no network, no interactive gates.

## Prerequisites

- Python ≥ 3.11 (stdlib only; the slice, the MCP server and the tests need
  no third-party packages).
- No install step is required: run from a checkout of this repository.
- Optional: `pip install -e .` provides the console scripts `codecompass`
  (CLI) and `codecompass-mcp` (MCP stdio server) declared in
  `pyproject.toml`.

All examples assume the working directory is the repository root (or that
`PYTHONPATH` points at it).

## MCP client configuration

The MCP server (`codecompass_mcp/`) speaks JSON-RPC 2.0 over stdio, one
message per line, MCP protocol version `2024-11-05`. For MCP clients that
take a server registry (Claude Desktop, Cursor and similar `mcpServers`
configurations), register:

```json
{
  "mcpServers": {
    "codecompass": {
      "command": "python3",
      "args": ["-m", "codecompass_mcp"],
      "cwd": "/absolute/path/to/codecompass"
    }
  }
}
```

Notes:

- `cwd` must be this repository root (or export `PYTHONPATH=/absolute/path/to/codecompass`
  in the client's environment) so `codecompass_mcp` is importable.
- Inside the Ananta host repository the path is `vendor/codecompass`:

```json
{
  "mcpServers": {
    "codecompass": {
      "command": "python3",
      "args": ["-m", "codecompass_mcp"],
      "cwd": "/absolute/path/to/ananta-dev/vendor/codecompass"
    }
  }
}
```

- The server is stateless per message; index artifacts are passed by path
  (`index_path`) in every tool call, so clients do not need server-side
  session state.

### Raw stdio smoke test (no MCP client required)

```sh
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
  '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"codecompass.health","arguments":{}}}' \
| python3 -m codecompass_mcp
```

Expected: `initialize` answers with `protocolVersion: "2024-11-05"` and
`serverInfo.name: "codecompass-mcp"`; `tools/list` returns the five tools
below; `codecompass.health` returns status `ok`.

## Tool reference

| Tool | Required arguments | Optional | Purpose |
|------|--------------------|----------|---------|
| `codecompass.health` | — | `index_path` | Server status; optionally verify an index artifact exists |
| `codecompass.index` | `repo_path`, `index_path` | `manifest_path` | Build the deterministic graph index for a repository |
| `codecompass.query` | `repo_path`, `index_path`, `question` | `limit` (1..50, default 10) | Rank repository files for a question, bounded evidence snippets |
| `codecompass.node` | `repo_path`, `index_path`, `node_id` | — | One graph node with bounded incident edges (`py:<file>::<Symbol>`) |
| `codecompass.architecture` | `repo_path`, `index_path`, `query_type`, `seed` | `field`, `depth` | Whitelisted kernel architecture query with evidence paths |

Index once per repository, then reuse the `index_path` artifact across
query/node/architecture calls.

## CLI as a client surface

The same capabilities are available without MCP:

```sh
python3 -m codecompass_slice index --repo <repo> --index /tmp/cc.json --pretty
python3 -m codecompass_slice query --repo <repo> --index /tmp/cc.json \
    --question "..." --limit 10 --pretty
python3 -m codecompass_slice node --repo <repo> --index /tmp/cc.json \
    --node-id "py:samplecalc/core.py::Calculator" --pretty
python3 -m codecompass_slice neighborhood --repo <repo> --index /tmp/cc.json \
    --node-id "py:samplecalc/core.py::Calculator" --direction outgoing --depth 2 --pretty
python3 -m codecompass_slice architecture --repo <repo> --index /tmp/cc.json \
    --query-type <whitelisted> --seed <name|node-id|path-fragment> --pretty
python3 -m codecompass_slice serve-mcp   # same stdio MCP server as above
```

## Ananta host mode

Inside the Ananta repository (`vendor/codecompass` submodule):

- Consume the slice through the CLI or the MCP adapter. Ananta hub/worker
  code integrates at those boundaries and never imports slice internals into
  orchestration code (see `docs/submodule-integration.md`).
- Quick access from the repository root:

```sh
PYTHONPATH=vendor/codecompass python3 -m codecompass_slice --help
```

- The host-level `ananta_contracts` package takes precedence on `sys.path`;
  the vendored copy keeps this repository importable standalone.

## Verification checklist (headless)

From a checkout of this repository:

```sh
python3 scripts/run_tests.py                  # 61 tests, stdlib unittest
python3 scripts/check_slice_boundaries.py    # layer separation (+ kernel parity
                                              # with --ananta-root when an
                                              # Ananta tree is present)
```

Deterministic fixture expectations (pinned in `tests/support.py`, fixture
tree `tests/fixtures/sample_repo/`): `file_count=11`,
`python_module_count=10`, `symbol_count=18`, `call_edge_count=13`,
`record_count=113`. An MCP client setup is verified when the stdio smoke
test above answers `initialize`, `tools/list` and `codecompass.health` as
described.