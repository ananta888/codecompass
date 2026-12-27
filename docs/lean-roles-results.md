# Five-role Qwen results

**No answers released in twelve attempts.** Use this experiment for diagnosis. The [compact cards](lean-chain-results.md) still gave better answers on this set.

| Output | Inference | Detail | Citation | Reliability | Total | Input tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Earlier compact cards | 2 | 11 | 3 | 1 | 17/48 | 7,849 |
| Earlier recursive | 0 | 11 | 3 | 0 | 14/48 | 14,737 |
| Creator drafts | 1 | 11 | 2 | 1 | 15/48 | included below |
| Released output | 0 | 0 | 0 | 12 | 12/48 | 49,364 |

Every final reliability point comes from an explicit abstention. Content credit is **0/24** and the error rate among released explanations is undefined. These results do not demonstrate a quality improvement. An independent AI reviewer used the existing reference answers and rubric with reconstructed creator evidence. The reviewer could see rejection status. A single run on known questions with AI grading cannot establish generalization. [Raw candidates, calls, routing, grades and control decisions](lean-roles-answers.json) include incorrect mathematical claims.

## Where the answers went

The planner chose direct application for every question. None of the 67 model-driven evidence decisions requested expansion. Five creator drafts and seven independent critic drafts failed the length or truncation checks. The critic accepted all seven eligible creator drafts. The verifier rejected all twelve remaining candidates, so the finalizer had no live benchmark candidates. The finalizer's slot was exercised separately with a repeated-prompt live test. Selection and veto logic were also tested with controlled responses.

In question 1 the creator correctly identified riemannHypothesis as the reused proof term and still received a veto. In question 12 it incorrectly treated the exponent as the number of summands and received the same veto. An unconditional rejection can hide errors and discard good answers at the same time.

## Controls

For each of six declarations we supplied one correct and one incorrect literal source claim to both decision prompts in isolation. Examples vary an exponent, a bound or a theorem name. A second run appended an explicit English verdict instruction to each prompt. A third run used the default prompts with a 64-token thinking budget for each verdict. The 72 decisions are separate from the hard-set score.

| Role and instruction | True claims accepted | False claims rejected | Accuracy |
| --- | ---: | ---: | ---: |
| Critic | 6/6 | 0/6 | 6/12 |
| Verifier | 0/6 | 6/6 | 6/12 |
| Critic with trailing instruction | 5/6 | 1/6 | 6/12 |
| Verifier with trailing instruction | 1/6 | 6/6 | 7/12 |
| Critic with 64 thinking tokens | 5/6 | 1/6 | 6/12 |
| Verifier with 64 thinking tokens | 0/6 | 6/6 | 6/12 |

The thinking run used 1,347 extra generated tokens. It reached the budget 21 times out of 24. Neither role improved on this small control set. We did not test a larger budget or run the full hard set with thinking enabled.

The default results are consistent with a fixed response tendency. The experiment cannot isolate the cause. The alternative prompt changed several votes and still missed most true claims at verification. We kept it as a diagnostic only.

## Reproduction

Use the [role server and benchmark commands](lean-roles.md) with the [same source and model](lean-chain-results.md). Run the controls with distinct output files, adding `--trailing` for the second run and only `--thinking 64` for the third.

```sh
python scripts/lean_role_controls.py --repo "$SRC" --index "$INDEX" \
  --server http://127.0.0.1:18755 --output controls.json
```

Qwen3-1.7B Q4_K_M ran on CPU via llama.cpp b13727, seed 42, thinking disabled, role defaults, no memory, five slots and three question workers. The server log confirmed kv_unified=false. Every one of 122 model calls passed the slot and fresh-cache checks. The model generated 3,367 tokens. We reused the same twelve collected source records and the precomputed TinyStories codec scores for nine creator contexts. Three direct or small cases used native ranking. Native RLM or flat selection was used, with the upstream RLM adapter tested separately. The optional disk memory was added after the run. The report records its equivalent off setting.

Lean 4.19 checked twelve dependency graph certificates. This test did not compile the complete upstream project, verify the model's natural-language reasoning or establish the Riemann hypothesis.

## Second full replay with shared feedback

The first run above used zero retries. The current default permits one revision. A second full run with four workers on the same twelve questions used the in-memory team journal, no cross-run memory and no thinking tokens. [Complete second run and grading](lean-roles-feedback.json) includes the feedback events and revised text.

| Stage | Inference | Detail | Citation | Reliability | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Creator, initial | 1 | 11 | 2 | 1 | 15/48 |
| Creator, revised | 1 | 8 | 1 | 1 | 11/48 |
| Released output | 0 | 0 | 0 | 12 | 12/48 |

Ten initial drafts matched the earlier run verbatim. Two differed but received the same grades. The same reviewer assessed the revisions. Four prompts returned format feedback. All eight model diagnoses selected the same missing-premise category. Three revisions lost a correct detail and one lost citation credit. All twelve revisions reached the verifier, which rejected every one. The finalizer again had no eligible text. The 168 calls consumed 80,315 input tokens and generated 4,245 tokens. The revision prompt also requested shorter answers, so this comparison cannot separate shortening from feedback.

A separate live fixture exercised the five slots and private memory twice. Another test ran the upstream RLM loop on question 5 with two real Qwen field selections. Routing was exercised on the local Qwen server with a synthetic rank-four zero-weight GGUF adapter enabled for the creator only. This tests adapter selection and reset. It does not measure learned behavior.

For the first run use a config containing `{"creator":{"retries":0}}` with three workers. For the second use defaults with `--workers 4`. Both runs predate the optional Thinking pass and used a closed thinking block.

## What to measure next

Hold the role and evidence constant. Report acceptance of true and false claims separately, alongside coverage, correct inferences and input and generation costs. Keep this evaluation out of student training. For a different architecture such as [NVIDIA Dory 2.0](https://huggingface.co/nvidia/NVIDIA-Nemotron-Labs-Dory2.0-4B-GGUF), internal block repetitions, generated thinking tokens and cross-role revisions are three separate variables. No Dory benchmark or template support is claimed here.

## Training and switching smoke tests

Two tiny Lean fixture runs produced 16 trace records. Four creator outputs were explicitly corrected to the known direct proof term. Export produced four training examples and no validation examples. A one-layer, randomly initialized 32-dimensional Qwen3 fixture completed one CPU epoch with 448 trainable LoRA parameters and wrote adapter safetensors. This validates the training path only. No useful student model or quality gain is claimed.

Two independent llama.cpp servers loaded the same Qwen weights under different aliases. Both revisions kept slot 1 for the creator. The default ChatML endpoint and a server-rendered template endpoint returned A/B/B for fallback and A/B/A for alternation across three rounds. This checks transport and policy, without measuring any difference between model families.
