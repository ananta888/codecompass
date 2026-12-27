# Five-role Lean harness

This opt-in experiment defaults to a single set of Qwen weights. The [Dory 2.0 comparison](lean-dory.md) uses two model servers. Each role has a dedicated llama.cpp sequence, an independent system prompt and a separate view of the same indexed sources. See the [measured results](lean-roles-results.md) before choosing it for a task.

## Run locally

Use the [Lean index and local model setup](lean-recursive.md). Lean 4 must be on PATH. Start an exclusive server from the repository root in a separate terminal.

```sh
python scripts/lean_role_server.py --binary /path/to/llama-server --model /path/to/qwen.gguf
```

The launcher uses the tested b13727 flags, five slots of 3072 tokens, separate KV buffers with `--no-kv-unified`, Q8_0 K/V, no RAM prompt cache and a private temporary directory for the slot erase endpoint. Use one harness process per server. Never use a shared inference endpoint. The server does not report its KV allocator flags over HTTP, so a custom launch must enforce the same flags. The client locks each slot within the process, erases it before and after each request and requires the expected slot, zero cached tokens, the requested temperature, an intact prompt and a positive post-call erase acknowledgement. This is inference isolation within a trusted process. It gives no protection against a malicious local server or host.

```sh
python -m codecompass_slice mini --roles --repo "$SRC" --index "$INDEX" \
  --server http://127.0.0.1:18755 --question 'Explain riemannZeta_eq_zero_re.'
```

For MCP set `CODECOMPASS_ROLE_SERVER` and optionally `CODECOMPASS_ROLE_CONFIG` on the host. Use `codecompass.query` with `lean_roles=true`. MCP callers cannot set the server, config, file locations for memory or executable code.

## Defaults and handoffs

| Slot | Role | Temperature | NCM | RLM | Depth | Nodes |
| --- | --- | ---: | --- | --- | ---: | ---: |
| 0 | planner | 0.4 | native | auto | 1 | 3 |
| 1 | creator | 0.6 | auto | native | 2 | 5 |
| 2 | critic | 0 | native | native | 3 | 5 |
| 3 | verifier | 0 | off | off | 2 | 5 |
| 4 | finalizer | 0.2 | off | off | 1 | 4 |

1. Lean checks the dependency graph before any model decision. Successful checks and immutable source rankings may be reused within a question. Lean does not check the prose or establish the mathematical theorem here.
2. The planner selects a strategy from four choices. The critic writes an independent candidate without seeing the strategy or draft. The creator receives the strategy and its own evidence.
3. The host rejects cut-off, oversized and missing or unknown numeric citations. The critic can veto the creator's draft. The verifier sees each surviving candidate separately, without role labels or earlier scores. It can block both.
4. The finalizer chooses an approved answer verbatim or abstains. Empty stages are skipped. The returned `content` is the release decision. Treat `artifacts` as untrusted debug data, including rejected drafts. Never display them as approved answers. `answer_verified` remains false.

### Feedback between roles

The in-memory team journal is active for each question. Handoffs use JSON data. A veto routes a reason code and cited source numbers to the creator. A rejecting critic or verifier performs a separate diagnosis when a revision is available. The model picks a category such as a missing premise, reversed implication, factor error or unsupported inference. These are suggestions and may themselves be wrong. The host handles invalid references, truncation and length failures. The finalizer can also request a revision by declining the available drafts.

The creator receives its previous attempt, the plan and the latest feedback. A new draft must pass the same checks from scratch. A repeated draft stops the loop. The original independent candidate is considered only once. The default allows one revision. Set `creator.retries` from 0 to 3 to adjust it. At most four creator attempts are possible. The response exposes the event list in `team`, the first attempt in `artifacts.creator`, and later attempts in `artifacts.revisions`. Only the selected text can become the final answer.

```mermaid
flowchart TD
    P[Planner] --> C[Creator]
    B[Blind critic draft] --> V[Verifier]
    C --> G[Format and citations]
    G --> R[Critic review]
    R --> V
    V --> F[Finalizer]
    G -->|Reject| T[Team feedback]
    R -->|Reject| T
    V -->|Reject creator| T
    F -->|Decline| T
    T -->|Retry available| C
    T -->|Limit or duplicate| X[Abstain]
    F -->|Select| A[Verbatim answer]
```

A retry applies when no answer has been selected. An independently approved alternative can still be selected after a creator veto.

Use `--role-config roles.json` in place of `--roles` to override individual fields. Valid settings include temperature 0–2, depth 0–4, budget 1–10 nodes, limit 1–512 output tokens per call (default 235, digit choices consume one), and memory off/write/recall. The final answer cap is 65 whitespace-delimited words. Each role uses its own settings for retrieval calls as well.

```json
{
  "creator": {"temperature": 0.5, "ncm": "original", "rlm": "auto", "memory": "write", "retries": 1},
  "critic": {"temperature": 0, "depth": 3, "budget": 6, "rlm": "original"},
  "verifier": {"ncm": "off", "rlm": "native", "limit": 1}
}
```

### Retrieval modes

- NCM `off` uses bounded statement and body excerpts. `native` builds deterministic evidence layers. `original` ranks fields using the [pinned upstream TinyStories codec](lean-recursive.md) and CodeCompass similarity scoring. The upstream generator is unused. `auto` uses native for small or direct cases and falls back to native on codec failure.
- RLM `off` takes flat evidence in source-number order up to the node budget. `native` traverses dependencies using constrained choices. `original` runs the upstream RLM completion loop with a restricted environment that accepts only valid numeric field and expansion decisions. It cannot run generated Python or contact a separate model. The same role slot handles all model decisions. Depth limits the dependency walk. `auto` skips small or direct graphs and otherwise uses native. Set `CODECOMPASS_RLM_ORIGINAL=1` to prefer the upstream loop in auto mode when available.
- Explicit original modes fail if their dependencies are missing. For RLM install the trusted revision in the harness environment with `python -m pip install 'git+https://github.com/alexzhang13/rlm.git@11bca9a755ab7ec62fde89481ca118d3046cea56'`. The adapter checks the core file digest. Test this integration with `CODECOMPASS_TEST_RLM=1 python -m unittest tests.test_lean_role_context`.
- Inspect `roles` for actual routing decisions and source IDs, and `calls` for slot and token accounting. The bounded excerpts can omit key conditions. A valid citation number alone says nothing about semantic support.

### Optional private memory

Set `CODECOMPASS_ROLE_MEMORY` to an absolute, private directory outside the indexed repository, for example `$HOME/.codecompass-roles`. The parent must exist. Use a separate root per user. Each role defaults to `memory: off`. With `write` each role replaces its latest private note in `<root>/<role>/<task-hash>/last.json`. The key covers the exact question, manifest and Lean chain. Notes include that role's outputs and source IDs, possibly sensitive source text. They remain until the operator removes them. Directory mode is 0700 and file mode is 0600 on POSIX. The host controls all files, roles are logical scopes within one process.

With `recall` the role can also reuse its own previous source IDs intersected with currently visible evidence. Previous private output text never enters prompts. If creator memory is enabled, a separate `<root>/team/<task-hash>/last.json` holds the most recent shared journal. It accepts only bounded round numbers, role names, event types, reason codes and numeric source references. In recall mode only the creator receives up to two earlier feedback events addressed to it. The blind critic receives no previous team verdicts. Keep memory off for independent evaluations. The CLI and MCP response may include all roles' debugging data irrespective of local memory settings.

## Tests

```sh
python -m unittest tests.test_lean_roles tests.test_lean_role_context tests.test_lean_role_interfaces tests.test_lean_team_memory
CODECOMPASS_TEST_SLOT_SERVER=http://127.0.0.1:18755 python -m unittest tests.test_lean_slots
python scripts/lean_roles_benchmark.py --workers 4 --repo "$SRC" --index "$INDEX" \
  --server http://127.0.0.1:18755 --output roles.jsonl
```

## Thinking budget

Set `thinking` independently per role, for example `{"critic":{"thinking":128},"verifier":{"thinking":256}}`. The default is 0. A positive integer up to 1024 enables Qwen3 ChatML thinking for role decisions, diagnosis and writing. Retrieval remains digit-only. For each enabled call, the runner opens the Qwen3 thinking tag, stops at its closing tag or the budget, then closes the tag before generating the answer. Only the answer pass uses a verdict grammar. The role's slot is cleared around each pass. Token totals include both passes and repeated prompt processing. Reserve space in the slot for the source, the thinking budget and the answer.

The intermediate text is ephemeral within the inference request sequence. It is omitted from role artifacts, memory, training candidates and harness logs. Keep server-side prompt logging off. `thinking_tokens` and `thinking_capped` report usage and exhaustion. This controls the number of generated tokens. Model quality still needs measurement.

## Teacher, student and per-role LoRA

A teacher can generate candidate responses. A reviewer supplies the correct targets for a smaller Qwen3 student. The student can share a base with its peers while using one trained adapter per role. Adapter weights are tied to the exact student base. Transfer reviewed examples between model sizes and train each adapter on its intended base.

### 1. Capture candidates explicitly

Set `CODECOMPASS_ROLE_TRACES` to an absolute private 0700 directory outside the indexed repository. Each completed question produces one 0600 JSONL file named by random run ID. This is separate from the memory setting. Anyone with access to the files can read source excerpts, user questions, drafts, corrections and decisions. Only enable capture on data suitable for training. Delete traces when no longer needed. No automatic uploads or training occur.

Each row contains one role invocation with task and source fingerprints, stage, round, prompt messages, answer, numeric choices where applicable, call metadata, previous record ID, team events for that round and final outcome. The SHA-256 ID identifies the complete record. Records remain `unreviewed` even when the answer was selected. A failed trial may contain useful negative examples, but an abstention alone does not identify a bad draft. Repeated drafts stop the loop with a duplicate event. Match related attempts by run ID and stage.

### 2. Review and export

Create a separate JSONL containing review decisions. Use actual record IDs from your trace. A correction supplies the desired output for that exact prompt. Reviewers must check the cited sources independently.

```json
{"id":"<record SHA-256>","decision":"correct","target":"<corrected answer>","reviewer":"reviewer-1"}
{"id":"<other record SHA-256>","decision":"approve","reviewer":"reviewer-1"}
{"id":"<third record SHA-256>","decision":"reject","reviewer":"reviewer-1"}
```

```sh
umask 077
cat "$CODECOMPASS_ROLE_TRACES"/*.jsonl > candidates.jsonl
python scripts/lean_distill.py --traces candidates.jsonl --reviews reviews.jsonl --output dataset
```

Only approved or corrected outputs enter the role-specific supervised fine-tuning files. The converter checks hashes, choices, duplicate prompts and conflicting targets. It splits by normalized question hash, assigning roughly 10% of tasks to validation. A small corpus can leave a split empty. Keep evaluation questions and related proof families separate from training even when prompts differ. The manifest contains counts and digests. A record hash detects accidental modification when compared with a trusted ID, it does not authenticate reviewers.

### 3. Train a student adapter

Use a separate environment with torch, transformers 4.57.6, peft 0.17.1 and accelerate. Use a trusted local dense Qwen3 Hugging Face checkpoint with safetensors and a ChatML tokenizer. The trainer uses only local files, masks prompt tokens, trains q_proj and v_proj and writes a new PEFT directory and training metrics.

```sh
python scripts/lean_train_lora.py --dataset dataset --role creator \
  --base /models/qwen3-student --output creator-adapter --epochs 1 --rank 8
```

Repeat for each role with enough reviewed examples. Test on held-out tasks before deployment. An adapter with a lower training loss can still make worse decisions.

### 4. Route requests

For llama.cpp convert the adapter using its matching base and the compatible llama.cpp PEFT-to-GGUF converter. A PEFT directory cannot be passed directly to llama-server. Launch with the same five-slot settings as above plus `--alias student --lora-scaled /path/creator.gguf:0 --lora-init-without-apply`. Use a separate port for a different model. Keep global scales zero. The server must expose its model alias, adapter inventory and per-request settings. Standard LoRA only.

Point the operator variable `CODECOMPASS_ROLE_ROUTES` at a JSON file such as the following.

```json
{
  "creator": {"server":"http://127.0.0.1:18756","model":"student","lora":0,"scale":1},
  "critic": {"server":"http://127.0.0.1:18756","model":"student"},
  "verifier": {"model":"teacher"}
}
```

Unspecified servers use the CLI or MCP role endpoint. The alias must match the server. With routing enabled the client explicitly zeros other adapters on every request and checks the response model for specified routes and the returned adapter scales. No global adapter state is changed. Every endpoint must support five isolated slots. The default template is Qwen3 ChatML. Disable routes for a single base without adapters.

### 5. Switch only on a revision

In the host routes JSON, a role can have a primary model and one secondary. For example, give the critic a second opinion on a revised draft while keeping the same creator.

```json
{
  "critic": {
    "model": "qwen",
    "switch": "fallback",
    "secondary": {
      "server": "http://127.0.0.1:18757",
      "model": "alternative",
      "template": "server"
    }
  }
}
```

- `fallback` uses A in round zero, then B for all revisions. `alternate` uses A, B, A, B. The first retry requires no approved answer. Switching is driven by the round, including format failures, not an HTTP error. An identical repeated draft stops the loop.
- The planner runs once. Other roles can switch independently. Evidence selection stays fixed within the question. A secondary gets the same role slot number on its own server. Both servers are checked before generating. Model identity, adapter selection and erase failures abort the transaction.
- With `template: server` the local endpoint must render messages via `/apply-template` and support raw `/completion` requests with digit grammars and non-thinking output. Set that role's `thinking` to 0. Check model-specific stop tokens and control markers before using a new template. The alternate server must meet the same isolation and telemetry requirements. For Dory use the dedicated `template: dory2` profile and runner documented above. The one-slot launch sometimes shown for Dory cannot be used as-is.

For an experiment, change one role at a time. If the verifier alone has an unconditional rejection bias, switching only the creator leaves the same bottleneck in place.
