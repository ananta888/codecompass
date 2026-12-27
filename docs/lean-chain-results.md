# Qwen3-1.7B · Lean proof-chain evaluation

The richer source graph did **not** improve generated answers on the 12 known questions. Keep `--lean-prompt` for evidence cards. Select `--lean-chain` to inspect the alternative. The full query exposes both. [Implementation and limits](lean-context.md)

| Input | Central inference | Detail | Citation | Reliability | Content /24 | Total /48 | Input tokens | Output limit hits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Raw prefixes | 1 | 11 | 1 | 0 | 12 | 13 | 11195 | 1 |
| Cards | 2 | 11 | 3 | 1 | 13 | 17 | 7849 | 3 |
| Chains | 0 | 12 | 1 | 0 | 12 | 13 | 7940 | 2 |

The first two rows reuse prior runs. Each answer received four binary grades from an AI assistant in an unblinded review. Content counts central inference and detail. Total includes citations and reliability. These are development scores on known questions, not a formal mathematical assessment or an independent estimate of generalization. [All three sets of raw answers, identifiers, scores and review notes in German](lean-chain-answers.json)

On question 1 the model substituted the application inside the previous theorem for the immediate proof term. On question 12 it still lost a factor when multiplying an inequality despite seeing the bound from the source. On question 7 it correctly cited the relation to the inverse character but invented an expansion of GRH. A displayed relationship can be useful for human navigation even when the small model misinterprets it.

## Replay

Use grh-compact/src from lsernau/grh-lean at 72fead102f663d5c7a407964a13dc0cf9d977207 as SRC. Use Qwen3-1.7B Q4_K_M GGUF (SHA-256 b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897) as MODEL. With llama.cpp b13727 on CPU, start the local server in a separate terminal.

```sh
llama-server -m "$MODEL" -c 8192 -np 4 -t 6 -tb 7 --port 18755 -ctk q8_0 -ctv q8_0 -fa on --cache-ram 0 --no-warmup
```

From the repository root run

```sh
python -m codecompass_slice index --repo "$SRC" --index /tmp/lean-index.json
python scripts/lean_chain_benchmark.py --repo "$SRC" --index /tmp/lean-index.json \
  --server http://127.0.0.1:18755 --output answers.jsonl
```

Replace the server option with `--dry-run` to export the inputs alone. The runner checks the source manifest, the German system prompt and the ordered declaration IDs. It uses greedy generation, seed 42, thinking disabled, a 235-token output cap and a 65-word instruction. No input was truncated. Ten chain answers exceeded 65 whitespace-separated words. A 2600-character context budget may shorten the rendered chain before tokenization. Parallel scheduling and hardware can affect outputs. The run used separately exported inputs and the same completion function. Incomplete server attempts were discarded. Every final prompt matched the export from the published implementation byte for byte.
