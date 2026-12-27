# Whole-source causal LoRA and incremental domain training

[lean_causal_lora.py](../scripts/lean_causal_lora.py) trains PEFT adapters on the next token in every UTF-8 Lean file under a local source root. The base weights are frozen. Each training call produces a separate checkpoint. A GGUF file or a lexical next-token overlay cannot be loaded as a Transformers training checkpoint.

## What was exercised

A CPU smoke test used a **tiny synthetic Qwen3** checkpoint with one layer, hidden width 32, a 260-entry byte vocabulary and a ByteLevel decoder. A local test copy was given a matching decoder because the original miniature tokenizer had none and failed the lossless round-trip check. With rank 2 on q_proj and v_proj, 224 parameters were trainable. The two synthetic Lean files contributed 54 source tokens plus two end markers. A second smoke test trained one domain, restored and compared the adapter tensors, then continued on the second domain. The two domain steps each covered 28 targets. These runs test plumbing only.

The [pinned Lean source](lean-chain-results.md) was inventoried separately. Its 794 files produced corpus digest `52fb47fd094902cd33d319880416271f7fdd55de7958e3a83df73b09bc13722f`. The [partition](../scripts/lean_domains.py) assigned 96 analytic, 127 arithmetic, 82 algebra, 111 geometry, 104 representations, 84 local, 125 construction and 65 final files. Twelve development teacher records were reconstructed against the referenced sources. Neither Qwen3-1.7B nor Dory2.0-4B was trained by this smoke test.

## Local requirements and capability checks

- Use an isolated environment with trusted, locally materialized dense safetensors, config and tokenizer files. Keep private checkpoints outside repositories. The Qwen3 smoke environment used torch 2.7.1+cpu, Transformers 4.57.6, PEFT 0.17.1, accelerate 1.10.1 and safetensors 0.8.0. Training on a real model requires separate capacity planning for weights, activations, logits, gradients and optimizer state.
- The [Dory2 BF16 config](https://huggingface.co/nvidia/NVIDIA-Nemotron-Labs-Dory2.0-4B-BF16/blob/main/config.json) specifies model type dory2 and Dory2ForCausalLM. **Transformers 4.57.6 in the smoke environment lacks this registration.** A separate trusted installation must natively implement that precise class, differentiable causal loss, supported attention kernels, a compatible tokenizer and PEFT projection modules. Dory1 support is insufficient. No compatible Dory2 training environment was verified. The CLI refuses unknown architectures, incompatible weights and unavailable target modules. It never substitutes another model. A tokenizer-only dry run cannot certify training support.
- The CLI sets offline flags, disables remote code and requires local safetensors. No checkpoint Python is requested. Model directories must contain ordinary files, with no symlinked shards. The model family is checked, not the advertised parameter count. Inspect the base file hashes to distinguish a real checkpoint from a tiny test model. The adapter rank and target names are fixed across a chain. Use `--modules` only with verified linear module names.
- Check rights to each corpus, base and exported adapter separately. No adapter is published, activated or automatically fed to an inference server.

## Full run or domain curriculum

Create a private output directory. Set BASE, SRC and OUT to absolute paths. The dry run hashes the model, checks the entire corpus and verifies tokenizer round trips before any optimization. It does not instantiate the model. Output directories must be new.

```sh
umask 077
python scripts/lean_causal_lora.py --base "$BASE" --source "$SRC" --output "$OUT/check"
PIN=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))["corpus_sha256"])' "$OUT/check/training.json")
```

For one whole-corpus pass use:

```sh
python scripts/lean_causal_lora.py --base "$BASE" --source "$SRC" --output "$OUT/full" \
  --corpus-sha256 "$PIN" --train --device cuda --length 512 --overlap 64
```

Alternatively use the following Bash curriculum. Choose a separate OUT per base model and role. A role label binds the checkpoint lineage. It does not change the causal loss or specialize behavior without reviewed examples. With identical settings and data, different role labels alone do not provide distinct instruction supervision.

```bash
set -e
previous=()
for domain in analytic arithmetic algebra geometry representations local construction final
do
  python scripts/lean_causal_lora.py --base "$BASE" --source "$SRC" --role creator \
    --domain "$domain" --output "$OUT/$domain" --corpus-sha256 "$PIN" \
    --train --device cuda --length 512 --overlap 64 "${previous[@]}"
  previous=(--previous "$OUT/$domain")
done
```

The previous adapter is loaded from safetensors into a fresh matching PEFT model. Tensor keys, shapes, restored values, base hash, role, corpus, partitions and prior adapter hash must match. Every step restarts AdamW and the seed. Recovery resumes from the last completed domain, not the middle of an interrupted optimizer step. Point `--previous` to that checkpoint and start the loop at the next domain. Duplicate or unassigned domains are rejected. The trainer records the hash of the previous report and adapter. Retain the whole chain. These hashes detect changes against trusted records and cannot authenticate an untrusted author.

## Targets, supervision and leakage

The loader streams one source file at a time, retaining that file's token list. Each file has an independent start token (BOS or EOS) and a terminal EOS. Every source token and terminal EOS appears in the loss once per epoch. Overlapping prefix tokens carry label -100. No file is cut to fit the context window. A mismatched tokenizer round trip, missing file, modification or coverage discrepancy invalidates the run. The training report stores paths relative to SRC, file hashes, token hashes, block counts and target counts. Domain totals refer to the current stage. The cumulative domain list indicates whether the whole source partition was trained.

Optional supervised targets are permitted only on a full run or the last domain. Add **one** of these mutually exclusive groups to the training command:

- `--role creator --teacher-jsonl "$TEACHER" --teacher-sha256 "$DIGEST"` for the twelve AI-reviewed development examples. [The validator](../scripts/lean_teacher_targets.py) regenerates them from pinned declarations. Their explanations are not kernel-certified. All twelve must be excluded from blind evaluation.
- `--role verifier --dataset "$DATASET" --review-manifest-sha256 "$DIGEST"` for a role-specific [distillation export](lean-roles.md). Use the SHA-256 of manifest.json, check reviewer authority independently and supply the matching role. The validation split is checked for duplicate prompts and never used for optimization.

A compatible, trusted local chat template is required for either option. Only answer and EOS labels are active for supervised examples. Overlong prompts fail explicitly. Use a longer supported context to avoid dropping the instruction. Reserve fresh proof families for evaluation. Once all 794 source files have been used for training, scores on questions about these sources describe in-corpus performance.

Run `python -m unittest tests.test_lean_causal_lora` for offline coverage, source integrity, role binding and continuation tests without model dependencies.
