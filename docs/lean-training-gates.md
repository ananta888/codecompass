# Training data from the paired Lean experiment

[Aggregate audit](lean-training-audit.json) · [Benchmark](lean-dory-results.md) · [Existing role trainer](lean-roles.md)

The local replay found **226 physical model calls** across 394 path records. The two paths shared 168 calls. There were 165 Qwen calls and 61 Dory calls. The planner, creator, critic and verifier made 29, 73, 86 and 38 calls respectively, including retrieval and constrained decisions. No candidate reached the finalizer. Reconstructing the private trace IDs does not rerun inference.

## Reassessment of all drafts

One AI reviewer reassessed all 60 drafts from their visible evidence, including the twelve independent critic texts. The queue stripped the model, role, feedback and veto fields. This was a retrospective review with some prior knowledge of the historical results. It cannot establish blinded generalization or mathematical correctness. The four digits measure core inference, additional detail, supporting citation and reliability, in that order. Each column has a maximum of twelve.

| Draft | K | D | B | V | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen creator | 1 | 11 | 2 | 1 | 15/48 |
| Qwen critic writing independently | 0 | 9 | 3 | 0 | 12/48 |
| Dory shared revision | 1 | 6 | 2 | 2 | 11/48 |
| Return to Qwen | 1 | 8 | 3 | 1 | 13/48 |
| Stay with Dory | 1 | 5 | 4 | 1 | 11/48 |

The 48 creator vectors agreed with the original review. Only question 1 earned core inference credit. Its source card had already supplied a direct explanation. The critic on question 9 recognized a nonzero product but introduced an unsupported isomorphism. The critic on question 12 pointed to the single-term bound but omitted the normalization and the bound on the number of terms. Both are useful error examples. No draft received training approval. The historical 19/48 upper bound selects the best creator revision after seeing the answers.

## Private replay

Run from the repository root with a private destination outside the indexed source tree. The input is a trusted paired benchmark JSON containing cases and a rubric. Supply a directory of role traces, a single candidate JSONL or the original private ZIP with a single candidates.jsonl entry. No archived scripts are executed. This importer accepts Qwen/Dory pairs with zero, one or two revisions, memory disabled, no adapter and the recorded role settings. When both policies stop before diverging, the two identical traces are assigned deterministic policy labels by run ID and counted once. It rejects broken request hashes, unsupported pairings and slot mismatches. It cannot reconstruct cache erasure from the archive alone.

```sh
umask 077
python scripts/lean_loop_dataset.py docs/lean-dory-answers.json "$PRIVATE/candidates.jsonl" "$PRIVATE/audit"
python scripts/lean_loop_dataset.py docs/lean-dory-answers.json "$PRIVATE/candidates.jsonl" "$PRIVATE/reviewed" \
  --plan "$PRIVATE/plan.json" --reviews "$PRIVATE/reviews.json"
```

The first invocation generates a review queue in blind.jsonl. Share only this file with an authorized reviewer of the underlying material. It contains original excerpts and drafts. The other files are private as well. A physical call ID joins the review to trace-links.jsonl, which maps each policy to its original trace ID. Request equality alone never merges repeated generations. The configured internal loop count describes a model run. Only externally visible revisions can receive independent grades.

A plan assigns each normalized task hash to one manually curated proof family. A family gets exactly one split. Assign paraphrases, neighboring theorems with shared proof steps and historical questions together. The importer enforces the declared partition but cannot determine semantic relatedness automatically. The source revision and manifest come from the case. Optional model hashes and internal loop counts are operator-supplied metadata.

```json
{
  "tasks": {"TASK_HASH": "grh-lean-compact"},
  "families": {"grh-lean-compact": "holdout"},
  "models": {"dory": {"sha256": "WEIGHTS_HASH", "internal_loops": 2}}
}
```

Allowed splits are train, validation and holdout. Missing plans exclude every task. For this audit all twelve questions were treated conservatively as one known development family excluded from training. They do not constitute a fresh evaluation set. The former 44/4 split separated question strings only. Every supervised output file in this audit is intentionally empty.

Review decisions use physical IDs. Each draft needs a four-bit score on the original output even if corrected. A grade_only decision can teach the evaluator on a permitted split. It never approves the proposed answer. Reject also excludes the response as a role target. Approve on a draft requires 1111. Correct requires an explicit changed target for the same prompt. Non-draft constrained targets must remain within the original choices. A reviewer must independently verify a correction and document any disagreement with the historical grade in an adjudication field. Reviewer names and hashes do not authenticate the reviewer. Protect the input files and verify their provenance separately.

```json
{
  "PHYSICAL_CALL_ID": {
    "reviewer": "reviewer-id",
    "version": "v1",
    "decision": "grade_only",
    "score": "0100",
    "note": "The bound is correct. The normalization is missing."
  }
}
```

The exporter writes historical and independent grades separately. Round deltas cover each KDBV component, including ties and regressions. Different revision prompts are unsuitable as automatic preference pairs. Approved role rows and evaluator rows have distinct directories. Duplicate supervised prompts with conflicting labels or splits stop the export. Keep the aggregate audit only after checking that its counts are safe to publish. Delete the private parent directory and all backups when the authorized retention period expires.

## Before any LoRA experiment

The preflight is a separate offline check. The existing trainer can still be invoked directly, so use preflight as an explicit workflow step. It never starts training or publishes an adapter.

```sh
python scripts/lean_loop_dataset.py preflight "$PRIVATE/reviewed/dataset" creator "$LOCAL_QWEN3" "$PRIVATE/policy.json"
```

The private policy must bind role, base_sha256 and manifest_sha256 to trusted values. Compute the former with scripts.lean_loop_dataset.base_digest on a trusted dense Qwen3 directory containing regular local files. Compute the latter with fingerprint on the parsed dataset manifest. Set minimum_train and minimum_validation to positive integer sample counts justified before the experiment. Require explicit confirmations for data_rights, model_rights, budget_confirmed and heldout_test_reserved. The existing trainer supports the five agent roles. A separate four-digit evaluator training recipe is still needed for the grader folder.

Use a new disjoint assessment family and compare the same frozen student with and without each adapter under matched budgets. Record training configuration, stepwise losses, adapter and base hashes, coverage and false approvals. A lower training loss alone is insufficient. Neither a student adapter nor a blind model comparison was produced by this replay.

For non-blind experiments, use memory_directory(root, project, model_hash, experiment) to create a private scoped directory and set CODECOMPASS_ROLE_MEMORY to its returned path in that process. Existing RoleMemory divides it by role, task and source snapshot. Run independent processes with separate roots and compare cold and repeated conditions. The paired importer requires memory off even if the directory exists.

```sh
python -m unittest tests.test_lean_loop_dataset tests.test_lean_distill tests.test_lean_team_memory
```
