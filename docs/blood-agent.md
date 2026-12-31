# Blood to Python for CodeCompass agents

## Integration plan and boundaries

1. Use the existing `RepositoryIndexer` and `SliceQueryService.query` results.
   Select one explicit Blood hit, inspect the source and reject stale or ambiguous
   matches. Keep normal indexing, retrieval and the Lean role/model paths unchanged.
2. Run the existing [closed lowering](blood.md#accepted-subset) on the exact bytes
   of this hit. The new domain mode narrows the subset to one or two i64 arguments
   and one i64 result. It adds no language features, callbacks or dependencies.
3. Exercise every tuple on the emitted Python. Optionally compare independent
   native observations from the pinned compiler. Leave the separate
   `codecompass verify` solver and its evidence vocabulary untouched.
4. Save an external bundle. Read it through the existing `node` and
   `neighborhood` APIs. Keep publication, deployment and edits to the source
   repository outside this operation.
5. TODO for later work — specify trap comparison and signed input literals
   before accepting them. Go and Rust require separate lowering and parity tests.
   No general equivalence proof is provided.

## CLI replay

Install this candidate and the [pinned grammar](blood.md#install). Start from
the CodeCompass checkout. This example selects the only exact fixture match.
Set `BLOOD_AGENT_TOOLS` to an operator-controlled directory prepared using the
[existing v0.0.28 instructions](blood-water.md#minimal-replay-on-ubuntu-2404-x86-64).
Keep it outside the repository and immutable during a run. Skip the water demo.

```bash
set -eu
repo="$PWD/examples/blood-agent"
work=$(mktemp -d)
codecompass index --repo "$repo" --index "$work/index.json" --strict
for name in next_cursor index_error distance; do
  codecompass query --repo "$repo" --index "$work/index.json" --question "$name" > "$work/$name.json"
  pin=$(python3 -I -c '
import json, sys
reply = json.load(sys.stdin)
hit, = reply["results"]
if reply.get("stale_sources") or reply.get("ambiguous_symbols") or hit["path"] != sys.argv[1]:
    sys.exit("refresh or disambiguate the query")
print(hit["source_sha256"])' "$name.blood" < "$work/$name.json")
  bundle="$work/$name"
  codecompass blood --repo "$repo" --source "$name.blood" --source-sha256 "$pin" \
    --domain 0..15 --native-tools "${BLOOD_AGENT_TOOLS:?set pinned tools}" --out "$bundle"
  for side in blood python; do
    codecompass node --repo "$bundle/sources" --index "$bundle/graph.json" --node-id "receipt:$side"
  done
done
```

Omit `--native-tools` for Python-only checks. CLI callers selecting a file
directly may omit `--source-sha256`. Agents should always bind it. Run legacy
sampling, Hypothesis, CrossHair or custom VM checks in separate bundles.
The domain is an inclusive range of nonnegative decimal i64 values used for
every axis. The Cartesian product must contain 1 through 256 tuples. The
agent must choose bounds appropriate to the specification. If any call hits
a precondition, postcondition or overflow trap, the whole domain fails.
No vector is discarded and native execution is skipped.

## API and stdio MCP

```python
from codecompass_slice.blood import run_domain

# repo, bundle and optional tools are pathlib.Path objects owned by the operator.
result = run_domain(repo, hit["path"], bundle, "0..15",
                    source_sha256=hit["source_sha256"], native_tools=tools)
if not result["passed"]:
    raise RuntimeError(result["first_failure"])
```

The Python API raises on unsupported inputs or unavailable tools. The stdio
tool `codecompass.blood` is discoverable but refuses execution until configured.
Use existing, absolute, physical directories. Restrict ROOT to approved public
specifications. Keep OUT private, writable and outside ROOT. TOOLS is optional
and must be separate from ROOT. Only run the server with trusted clients, as
other CodeCompass tools also accept filesystem paths.

```bash
CODECOMPASS_BLOOD_ROOT="$repo" CODECOMPASS_BLOOD_OUT="$work" \
CODECOMPASS_BLOOD_TOOLS="$BLOOD_AGENT_TOOLS" codecompass-mcp
```

Use a hit from `codecompass.query` for the same ROOT. This example requests
the LF fixture in this patch. Replace the digest when the source changes.

```json
{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"codecompass.blood","arguments":{"source":"distance.blood","source_sha256":"ada09f868c110096a2e6f4299cbb4f78bcd8a88cb5dc82057342fa043daf5907","domain":"0..15","native":true}}}
```

The client must supply the relative file, digest and domain. Only the boolean
`native` is optional (default false). The host allocates a fresh bundle name.
No client-supplied executable, output path, backend flag or repository override
is accepted. Read `result.content[0].text` as JSON. Stop on `isError`, CLI
nonzero exit, missing completion receipt or `passed != true`. Inspect
`first_failure` for a concrete counterexample when available. Do not retry
with weaker settings or overwrite an earlier bundle.

## Evidence contract

- `subset_checked` means the pinned grammar and closed translator accepted
  the source. It says nothing about an official compiler run.
- `compiler_checked` in native mode records successful check/map/show.
  `blood.engine`, `runtime_cases` and the hashed files in `native/` record
  execution separately. The [release manifest](blood-water-sources.json)
  supplies provenance. The installed adapter pins the compiler, MIT license,
  standard store and Clang tree independently of the input repository.
- The existing Bubblewrap sandbox sees a staged unit, generated package and
  test harness, read-only tools and system libraries, plus ephemeral state.
  No repository mount or network. The compiler runs frozen, map/show use
  read-only store mode and native tests run offline. Failure has no host,
  VM or cached-result fallback. Python runs only the generated template
  in an isolated child. Do not run scripts supplied by a repository.
- `bounded_passed` means all generated Python calls returned. Native parity
  is explicitly `not_requested`, `not_run`, `mismatch` or `finite_match`.
  Only the last compares the complete grid successfully. The native harness
  contains inputs only. Each result must have the expected test identity,
  engine and debug source line. A mismatch fails with `translation_mismatch`.
- Check the returned SHA-256 against `receipt.json`, then check `files`,
  `map_sha256` and `blood.evidence`. Both graph nodes bind that receipt.
  Full Python cases and mismatches stay in the receipt to bound graph replies.
  Raw native reports include run-specific measurements, so receipt hashes can
  change across runs. These are unsigned records. Both proof fields remain
  `none` and `equivalence_proved` remains false.

## Independent controls

Run `python -m unittest -v tests.test_blood_agent` with the adapter installed.
Set `BLOOD_AGENT_TOOLS` to include the native controls. Each family uses all
256 ordered pairs in 0 through 15. The test substitutes one expression in
the generated Python only, without changing the Blood input, native harness
or runtime contracts. The mutations still satisfy those contracts.

| Family | Independent oracle | Python mutation | Expected mismatches |
| --- | --- | --- | ---: |
| Cursor at end boundary | `min(cursor + 1, end)` | Increment by zero | 120 |
| Invalid index error code | `int(offset not in range(length))` | Allow offset equal to length | 16 |
| Symmetric distance | `abs(left - right)` | Zero the ascending branch | 120 |

The error code is ordinary data. Explicit Blood `fails`, effects, tuples,
calls and division remain unsupported. The independent oracles live only in
the tests. Agreement between two implementations alone cannot establish
that an arbitrary specification expresses the intended behavior.
