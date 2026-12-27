# Private German teacher targets for the Lean creator

The private dataset contains twelve explanatory targets for the known development questions. The source review mapped 52 references to original declarations in [the pinned Lean checkout](https://github.com/lsernau/grh-lean/tree/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src). The public repository contains the verifier and synthetic tests. The private JSONL must remain outside source indexing, retrieval, model memory and evaluation prompts.

Each example has system, user and assistant messages. The user message contains the original question and numbered declaration names. It includes no retrieved source text, earlier agent attempts, reviewer votes or grades. The assistant message supplies the German explanation with matching citation numbers. These longer teaching examples are not constrained to the short production answer budget.

The references were authored and checked by an AI against the Lean sources. The verifier enforces the reviewed question, answer and reference map via a digest. It reopens every declaration, checks file content and location, validates citation coverage and regenerates the record. These operations cannot certify the mathematical meaning of German prose. The dataset marks every answer as unverified by the kernel.

## Verify or regenerate

Use a private working directory and a trusted copy of the dataset. Set `SRC` to the checkout's `grh-compact/src` directory, and `TEACHER` to the original private JSONL. The complete file digest for this version is `7882df6488ca877520140a5c1d4de452a752a97185fb077e27866ec55e79c62a`.

```sh
umask 077
PRIVATE=$(mktemp -d)
python scripts/lean_teacher_targets.py --src-root "$SRC" --input "$TEACHER" --verify
python scripts/lean_teacher_targets.py --src-root "$SRC" --input "$TEACHER" --output "$PRIVATE/rebuilt.jsonl"
python -m unittest tests.test_lean_teacher_targets
```

The exporter accepts the pinned private records or their five reviewed fields (`i`, `family`, `question`, `target`, `ids`). It discards unrelated fields and refuses changed answers or source spans. Verification additionally requires the entire parsed record, including provenance and messages, to match the reconstructed value. A digest identifies a particular version. It does not authenticate the reviewer.

## Training boundary

Use these records only for supervised creator training with assistant targets. Never use them as verifier decisions, automatic approvals or independent test labels. All twelve records belong to the same development group even where the finer topic labels differ. Do not treat different questions from this group as validation. After training, a rerun of these twelve questions measures behavior on familiar material. Use independent, unpublished proof families and disjoint examples to evaluate generalization.

The dataset contains repository, revision, relative source path, one-based inclusive line numbers, half-open UTF-8 byte intervals and SHA-256 digests. Source locations are lexical. The independent [compiler controls](lean-family-holdout.md) apply to Lean core, not these GRH explanations.
