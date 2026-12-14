# Submodule integration (LOK-44)

This repository is designed to be consumed as a **git submodule** of the
Ananta host repository (e.g. checked out at `vendor/codecompass`) *and* to
run fully standalone. Both modes share one rule set, enforced by
`scripts/check_slice_boundaries.py`.

## Standalone mode (this repository, as submodule)

- Python ≥ 3.11, stdlib only — no install step required for the slice, the
  MCP server or the tests.
- `python3 scripts/run_tests.py` and `python3 scripts/check_slice_boundaries.py`
  work from any checkout.
- The graph kernel (`ananta_codecompass/`) and the contracts subset
  (`ananta_contracts/`) are vendored first-class packages. The kernel's only
  host touchpoint — the worker visual-metrics sidecar — is imported inside
  `try`/`except` and degrades gracefully when the Ananta worker tree is
  absent (documented in `reports/slice-boundary-baseline.txt`).

## Host mode (inside the Ananta repository)

Inside Ananta the host-level `ananta_contracts` package takes precedence on
`sys.path`; the vendored copy exists so this repository stays importable on
its own. The Ananta hub/worker trees integrate the slice through the CLI or
the MCP adapter (`codecompass_mcp/`), never by importing slice internals
into orchestration code.

## Kernel parity (transition period)

While the Ananta repository is still the upstream for the L1 kernel, the
vendored items stay byte-identical to their Ananta originals:

- `ananta_codecompass/` (entire tree)
- `ananta_contracts/codecompass_graph_limits.py`
- `ananta_contracts/codecompass_semantic_partitions.py`

The gate (`scripts/check_slice_boundaries.py`) checks parity whenever an
Ananta tree is discoverable (`../ananta-dev`, `../ananta`, `$ANANTA_ROOT`,
`--ananta-root`). `scripts/sync_kernel_from_ananta.py` copies declared items
from an Ananta checkout (`--dry-run` to preview, `--prune` to drop files
that no longer exist upstream).

**Cutover:** once Ananta switches to consuming this repository as a
submodule (no more kernel edits inside Ananta), the parity rule is removed,
this repository becomes the single source of truth, and
`sync_kernel_from_ananta.py` is retired. The boundary rule (Rule 1) stays.

## Baseline exceptions

Reviewed exceptions live in `reports/slice-boundary-baseline.txt`:

- `layer:` entries allow a documented top-level forbidden-root import in a
  parity-frozen kernel module (e.g. `ananta_codecompass/vector_engine.py`
  binds to the Ananta worker retrieval facade; the slice read path never
  imports it).
- `parity:` entries allow a documented divergence of a vendored file from
  its Ananta original (e.g. `ananta_codecompass/graph_store.py` wraps the
  worker metrics import in `try`/`except` for standalone degradation).

The gate ratchets: an entry that is no longer needed (violation gone, files
byte-identical again) fails the gate, so the baseline shrinks with the code.
