# Recursive Qwen replay

Compact cards scored highest at 17/48. The new recursive controller reached 14/48, the four-stage harness scored 11/48 and the same harness with a trained NCM tokenizer reached 12/48. No central inference passed in any of the three new runs. The extra point for the tokenizer came from the citation column. All three are opt-in experiments.

| Method | Inference | Detail | Citation | Reliability | Total /48 | All input tokens | Limit hits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Prefix | 1 | 11 | 1 | 0 | 13 | 11195 | 1 |
| Cards | 2 | 11 | 3 | 1 | 17 | 7849 | 3 |
| Chain | 0 | 12 | 1 | 0 | 13 | 7940 | 2 |
| recursive | 0 | 11 | 3 | 0 | 14 | 14737 | 4 |
| native_multistage | 0 | 10 | 1 | 0 | 11 | 34554 | 0 |
| original_multistage | 0 | 10 | 2 | 0 | 12 | 32416 | 0 |

The earlier rows reuse [previous runs](lean-chain-results.md). [New answers and individual grades](lean-recursive-answers.json) include source IDs, selection traces, token counts, audit flags and structural certificate digests. A separate AI reviewer graded the new answers using the same four binary criteria and reference expectations without seeing the earlier card and chain grades before rating the first run. The same reviewer then scored both multistage runs. The reviewer saw the actual evidence. Different reviewers, one corpus, known questions and a single run limit comparisons.

All twelve structural checks passed in each run. Lean 4.19.0 checked the first two runs, Lean 4.35.0 checked the original-codec run. The source project requires Lean 4.35.0 and had no compiled Main.olean here. The project audit was therefore unavailable. The extra audit was tested using a local compiled fixture including rejection of sorryAx and an additional axiom. Neither structural checks nor the fixture certify the original mathematical argument or explanations.

## Cost and failure analysis

In the single-answer recursive run, the 26 single-digit decisions consumed 8313 input tokens. Only one requested deeper expansion, on question 8. The 12 answer calls consumed 6424 input tokens and generated 2174 tokens. Ten answers exceeded 65 words by whitespace count. The model cited only existing numbers when it used numeric references, yet repeatedly misrepresented their meaning. On question 12 it misread a power as a product. On question 1 it reversed the direction of reuse. The static certificate intentionally makes no claims about those statements.

## Reproduction

Use the [same source checkout, index, weights and server settings](lean-chain-results.md) with Lean 4 on PATH. The tested cloud CPU runner was llama.cpp b13727, four 2048-token slots, six threads, seven batch threads, quantized Q8_0 key/value cache and no prompt cache. Qwen3-1.7B Q4_K_M ran with thinking off, greedy sampling, seed 42, ChatML and a 235-token answer limit.

```sh
python scripts/lean_recursive_benchmark.py --repo "$SRC" --index /tmp/lean-index.json \
  --server http://127.0.0.1:18755 --output recursive.jsonl
```

The Python harness rechecks the question set, source manifest and ordered declaration IDs against the chain benchmark. The experiment prepared inputs before launching llama-server and used the harness replay function. We regenerated all inputs and replayed the recorded decisions to check the final contexts and certificate hashes. The selection step changes the visible text and total inference budget. It does not feed the model any reference answers or grades.

## Mini harness follow-up

The `native_multistage` and `original_multistage` rows use the same local Qwen weights, four answer phases, 88-token caps on each intermediate note and the original 235-token final limit. The final prompt adds a two-sentence instruction. Only final answers were graded. The first recursive run and the native multistage run saw identical source text for each question. The multistage instruction, retained notes and extra compute all change together. Input totals count all Qwen calls but exclude codec processing.

The original-codec trial uses the upstream HazyResearch TinyStories tokenizer for field ordering plus CodeCompass's own multiscale overlap heuristic. It is not a trial of the TinyStories story generator as a mathematical assistant. It is also not a trial of the full RLM REPL. The separate seed-7 upstream example produced twelve levels on CPU using PyTorch 2.7.1+cpu. The trusted checkout revision, asset instructions and mode policy are in the [mini harness guide](lean-recursive.md).

For the original-codec trial, a Lean subprocess timed out during parallel CPU inference. The first four complete outputs were retained. The other eight questions were run again after setting one Lean job and a 90-second deadline. Every recorded answer has a successful structural certificate. No answer was selected based on its grade.

Use the same benchmark command with `--multistage --ncm native` and `--multistage --ncm original` and a different output file for each. The experimental auto policy is a routing rule, not a separately measured accuracy result.

Of 36 possible intermediate notes, 11 passed the format filter in native mode and eight with the original codec. No final output hit the token limit in either staged run. Zero native and two original-codec answers exceeded 65 words. Switching the codec changed the chosen context in ten of twelve cases. Each run made 26 selection calls with one request to open a deeper level. In an additional routing check, auto chose native for three direct terms and the original codec for nine questions. The routing check did not generate another set of answers.

### Upstream smoke test

Running the official TinyStories example directly and via scripts/ncm_example.py produced matching SHA-256 digests of the generated UTF-8 output on this machine, `12554e5ce7a2dc59e38b8f13aa1fa8b5129e3b1ebacc275a8b764378f1e5454a`. Different hardware or library versions may yield another sample.
