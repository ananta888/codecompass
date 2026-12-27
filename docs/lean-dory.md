# Dory 2.0 and Qwen on the Lean hard set

The [results](lean-dory-results.md) compare two routing policies on the same initial work. Both start with Qwen. Dory handles the first revision. If another revision is needed, `alternate` returns to Qwen and `fallback` stays with Dory. A second revision is necessary to distinguish the policies. An early answer or duplicate can end both paths before that point.

## Models and runners

- Initial model and return model are Qwen3-1.7B Q4_K_M on llama.cpp b13727. SHA-256 of the weights is `b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897`.
- Dory weights are [Me-Daniel DMix Q4_K_M](https://huggingface.co/Me-Daniel/NVIDIA-Nemotron-Labs-Dory2.0-4B-GGUF/blob/f63c59bb64da9bc27dfa323496fd144d0b17c906/Nemotron-Labs-Dory2.0-4B-2.7G-DMix-Q4_K_M.gguf). Check the 2,687,700,128-byte file against SHA-256 `432afbb6dfd9d6c0acbed345fbf01eff3c75c5afaf5d35c8573a63a840cbdb4d`. Weights and binaries are external.
- [NVIDIA's model card](https://huggingface.co/nvidia/NVIDIA-Nemotron-Labs-Dory2.0-4B-GGUF) describes the internal recurrence. The tested [Dory llama.cpp revision](https://github.com/shan18/llama.cpp/tree/c7a2009584dce855eb7dece379010e89f1ceb521) supports the metadata overrides and the hybrid recurrent state. Build it separately and avoid mixing the two runners' shared libraries.
- The Dory profile requests two internal loops per generated token, last-loop attention KV storage, F16 KV, flash attention, no context shifting, a non-thinking Jinja template and five distinct slots. The optional `--loops` range is 1–4. `--kv-mode per_loop` changes the attention cache inside a sequence. Both choices retain isolated role sequences. These internal passes are independent of creator retries and Qwen thinking tokens.

## Launch from the repository root

Set `Q_BIN`, `Q_MODEL`, `D_BIN` and `D_MODEL` to absolute local paths. Start each server in its own terminal. For a memory-limited machine run just the one needed for the current stage. Keep unrelated clients off both endpoints.

```sh
python scripts/lean_role_server.py --binary "$Q_BIN" --model "$Q_MODEL" --port 18755 --alias qwen
python scripts/lean_role_server.py --binary "$D_BIN" --model "$D_MODEL" --port 18756 \
  --dory2 --cpu --loops 2 --kv-mode last_loop --ctx-per-slot 2048
```

The role client requests a rendered prompt from the Dory server with thinking disabled and requires an exact match to the tested two-message ChatML template. On a template mismatch, wrong alias, unexpected KV reuse, missing slot erase or truncated input the call fails. The alias identifies the configured endpoint. Verify the file hash and startup log separately to establish which model and loop count were loaded.

## Compare

Use the [same source and index](lean-chain-results.md), Lean 4 on PATH, and the [optional original NCM tokenizer](lean-recursive.md) to reproduce adaptive ranking. Leave training trace capture off. All live requests use the same role temperatures and limits as the [role harness](lean-roles.md) with two retries enabled. The planner runs once, and source selection remains fixed per role across revisions. All roles that act in a revision use that round's model. Vetoes still apply.

For two running servers use the following command.

```sh
python scripts/lean_dory_benchmark.py --repo "$SRC" --index "$INDEX" --output pairs.jsonl
```

For one running server at a time, use the following three commands, switching the server between commands. Use fresh output filenames in a private working directory. Intermediates include drafts and source text. Only use trusted files from the same run.

```sh
umask 077
# Qwen
python scripts/lean_dory_benchmark.py --repo "$SRC" --index "$INDEX" --stage initial --workers 4 --output initial.jsonl
# Dory
python scripts/lean_dory_benchmark.py --repo "$SRC" --index "$INDEX" --stage fallback --previous initial.jsonl --output fallback.jsonl
# Qwen
python scripts/lean_dory_benchmark.py --repo "$SRC" --index "$INDEX" --stage alternate --previous fallback.jsonl --output pairs.jsonl
```

A paired record includes both outputs, actual model and slot per call, the revision number and a digest over the full request inputs. The first two rounds run once. Replaying a shared response requires identical input and the expected model. Both policies account for that request in their individual cost totals. Count a shared request just once for combined physical work. Elapsed time includes contention with other workers. Separate tokenizer vocabularies limit direct token comparisons. The runner does not assign mathematical grades.

## Configure an individual question

Use `--role-config` with `{"creator":{"retries":2}}`. For the complete four-role switch, generate the host routes file with the same helper as the benchmark. Change the final argument to `"fallback"` for the other policy.

```sh
python - <<'PY' > routes.json
import json
from scripts.lean_dory_benchmark import routes
print(json.dumps(routes("http://127.0.0.1:18755", "http://127.0.0.1:18756", "alternate")))
PY
export CODECOMPASS_ROLE_ROUTES="$PWD/routes.json"
python -m codecompass_slice mini --repo "$SRC" --index "$INDEX" --role-config roles.json \
  --server http://127.0.0.1:18755 --question 'Explain riemannZeta_eq_zero_re.'
```

Both endpoints are required for an individual mixed-model question. A shorter example for switching just the verifier follows. The server alias must match the configured model.

```json
{"verifier":{"model":"qwen","switch":"fallback","secondary":{"model":"dory","server":"http://127.0.0.1:18756","template":"dory2"}}}
```
