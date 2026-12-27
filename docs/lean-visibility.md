# Where exact Lean fragments leave a role's view

The [digest-only report](lean-visibility.json) replays the [original Qwen and Dory experiment](lean-dory-results.md). It checks 30 hand-selected fragments on twelve known questions. Each comes from a target declaration or its second retrieved source. These exploratory probes include proof references and bounds. They are neither an exhaustive premise list nor independent labels of correctness.

| Role | Visible in intended source | Lost in chain fields | Lost during field selection | Lost to final rendering | Also found only under another source among all missing cases |
| --- | ---: | ---: | ---: | ---: | ---: |
| Planner | 12 | 4 | 14 | 0 | 4 |
| Creator | 20 | 4 | 6 | 0 | 5 |
| Critic | 16 | 4 | 10 | 0 | 5 |
| Verifier | 26 | 4 | 0 | 0 | 2 |

The four fragments missing from all role inputs survived in extracted steps for questions 3, 4 and 5 (two in question 5). They did not survive in the shortened statement and body fields used for role context. This locates an upstream representation loss. A global search across the final prompt would give false positives for source-specific visibility. In question 9, for example, the same condition occurs in two declarations and is absent from the creator's view of the second. An equivalent paraphrase can also escape literal matching.

The archive contains 394 trace entries including 134 selector prompts. The audit compares the sources field of the remaining 260 messages to a replay of the recorded NCM plan, role selection and rendering limits. Questions, candidate answers and feedback are excluded. Both paths and all repeated rounds agree on the same 48 question-role views. The finalizer never ran. Trace entries include shared requests and are not counts of physical model calls.

## Replay

Use the [pinned source and matching index](lean-claims.md) and a private copy of the historical training archive with its `candidates.jsonl`. No model server is required. The archive is not published.

```sh
python scripts/lean_visibility.py --repo "$SRC" --index "$INDEX" --archive "$ARCHIVE" --output visibility.json
python -m unittest tests.test_lean_visibility
```

By default the command repeats the source queries. Use `--rows` to supply the original local JSON array from `scripts.lean_recursive_benchmark.collect` instead. Both paths were checked. The script validates row hashes and order, task identities, manifest IDs, indexed declarations, source file hashes and exact prompt reconstruction. Unknown revisions or changed inputs stop the audit. No files are extracted from the archive.

Offsets are zero-based, half-open UTF-8 bytes from the start of the corresponding file. Match each question and retrieval rank to its ID in the paired records. The index establishes declaration membership, not complete text coverage. All probes refer to already retrieved declarations. The experiment cannot quantify missed retrieval, semantic equivalence, causality or generalization. A missing fragment means only that the exact string was absent in its intended slot.
