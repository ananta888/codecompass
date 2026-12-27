# Continuing the Qwen3 verifier on Lean declaration lines

**Experimental only.** The validation-selected adapter rejected seven of twelve exact matches. The previous adapter rejected three. The predefined release criterion failed.

| Checkpoint | Correct / 36 | Exact rejected / 12 | Changed accepted / 12 | Missing accepted / 12 | Missing recognized / 12 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen3-0.6B | 14 | 4 | 6 | 5 | 0 |
| Previous verifier LoRA | 15 | 3 | 9 | 5 | 3 |
| Block 1, step 151 (selected) | 23 | 7 | 5 | 0 | 12 |
| Block 2, step 5 | 25 | 7 | 3 | 0 | 12 |

Missing-source detection accounts for the gain. On the 24 examples with a source, the selected adapter got 11 right versus 12 for the previous adapter and 14 for the base. The literal JSON null makes absence easy to detect. An exact string comparison with a null check solves this task by construction.

## Protocol

Each file supplies one declaration line and three probes. A changed proposal replaces the last character of the declaration name. An exact proposal copies the line. A missing probe removes the source. Only source and proposal enter the verifier prompt. The metric uses the highest of three digit logits. An abstention on an exact match counts as a rejection.

The previous adapter continued on 16 analytic files, then its best checkpoint continued on 16 arithmetic files. Each block used 200 AdamW updates to 24,576 trainable parameters in the final attention output projection. Frozen features were extracted two prompts at a time. Validation used four algebra files throughout. The lowest validation cross entropy selected block 1 (0.298 versus 0.349 for block 2 and 1.085 for the prior adapter). The selection was written before model evaluation on geometry. The higher block 2 test score is descriptive only.

The geometry test has 12 independent file groups with correlated probes. Files and domains were separated for continuation. Pretraining exposure is unknown. This measures lexical matching only. It cannot establish Lean proof validity or end-to-end RAG quality.

## Reproduction

Use the pinned local Qwen3 base, previous PEFT adapter, and matching Lean source tree. Use fresh output directories. The [aggregate report](lean-verdict-blocks.json) records split hashes, model revision, package versions, settings, and confusion matrices. The CPU run took 104.7 seconds with two threads and 1.39 GiB peak RSS.

```bash
python scripts/lean_block_data.py "$SOURCE" "$BLOCKS"
OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 python scripts/lean_verdict_blocks.py \
  --base "$BASE" --previous "$PREVIOUS_ADAPTER" --data "$BLOCKS" --output "$OUTPUT"
```
