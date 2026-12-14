---
name: codecompass
description: Use the CodeCompass vertical slice to index a code repository and answer grounded code-navigation questions (symbol ranking, node lookup, bounded neighborhoods, whitelisted architecture queries) via CLI or stdio MCP. Use when asked where something is implemented, what a symbol calls, or how modules relate, instead of ad-hoc grep.
---

# CodeCompass slice skill

## When to use

- "Where is X implemented / who calls Y?" → index once, then `query`/`node`/`neighborhood`.
- Architecture evidence questions (impact of a DTO, service dependency chains) → `architecture` with a whitelisted query type.
- Do NOT use for free-form graph queries: only whitelisted kernel query types exist (`dto-impact`, `controller-test-coverage`, `field-policy-impact`, `service-dependency-chain`).

## Prerequisites

- Python ≥ 3.11, stdlib only. Run from the repository root (or add it to `PYTHONPATH`).
- Index first; every read command needs the index artifact produced by the same repository tree.

## Workflow

1. Index (deterministic; re-running on an unchanged tree is a no-op):

   ```sh
   python3 -m codecompass_slice index --repo <repo-root> --index <path>/index.json --pretty
   ```

   The result envelope (`codecompass.slice.index_summary.v1`) reports
   `manifest_hash` (content identity of the tree), symbol/edge counts and
   parse errors. `parse_errors` non-empty means some modules were not
   analyzed — say so in the answer.

2. Answer questions:

   ```sh
   python3 -m codecompass_slice query --repo <repo-root> --index <path>/index.json \
       --question "<question>" --limit 10 --pretty
   ```

   Each result carries `score`, `symbols`, bounded source `snippets` and
   `relations`. Cite snippets, not memory.

3. Drill into one symbol:

   ```sh
   python3 -m codecompass_slice node --repo <repo-root> --index <path>/index.json \
       --node-id "py:<file>::<Qualified.Name>" --pretty
   python3 -m codecompass_slice neighborhood --repo <repo-root> --index <path>/index.json \
       --node-id "py:<file>::<Qualified.Name>" --direction outgoing --depth 2 --pretty
   ```

4. Whitelisted architecture queries:

   ```sh
   python3 -m codecompass_slice architecture --repo <repo-root> --index <path>/index.json \
       --query-type dto-impact --seed <SymbolOrPath> --pretty
   ```

## MCP alternative

`python3 -m codecompass_mcp` speaks MCP over stdio (JSON-RPC 2.0, protocol
`2024-11-05`) with tools `codecompass.health`, `codecompass.index`,
`codecompass.query`, `codecompass.node`, `codecompass.architecture`. One
JSON message per line; tool results are JSON envelopes with bounded
`content` text.

## Evidence honesty rules

- Call edges are typed `calls_probable_target` (heuristic, confidence 0.6).
  Never present them as hard truth; the kernel flags them as such.
- Unresolved call sites are counted in the summary; a high unresolved count
  means the answer may be incomplete.
- Never invent node ids: they follow `py:<file>::<qualified-name>` and
  `file:<path>` and must come from index/query/node results.
- Bounded limits apply everywhere (query limit ≤ 50, depth ≤ 10, snippet
  caps); results are truncated explicitly (`truncated` flag), not silently.
