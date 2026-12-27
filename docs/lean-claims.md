# Testing literal Lean claims against original source

The [replay report](lean-claim-results.json) covers the twelve development questions in the [paired experiment](lean-dory-results.md). Each question gets a literal match, a single change and a missing source. The deterministic evaluator returned **12 supported, 12 contradicted and 12 insufficient evidence** as expected. These are software controls for lexical comparison. They provide no estimate of mathematical reasoning accuracy. The reference field is extracted from the same file that the evaluator reopens.

For example, the direct term in question 1 is `riemannHypothesis`. Its implementation one level down would be the wrong literal answer. In question 9 the mutation replaces `s.re ≠ 0` with `s ≠ 0`. In question 12 it drops the factor 2 before `rexp v`. The control checks the exact normalized expression. A formally equivalent alternative could also fail that comparison.

## Reproduce the checks

Set `SRC` to `grh-compact/src` of [the pinned repository](https://github.com/lsernau/grh-lean/tree/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src). Run from the CodeCompass root. Use a new destination outside the indexed source.

```sh
OUT=$(mktemp -d)
python -m codecompass_slice index --repo "$SRC" --index "$OUT/index.json"
python scripts/lean_claims.py --repo "$SRC" --index "$OUT/index.json" --output "$OUT/claims.json"
python -m unittest tests.test_lean_claims tests.test_lean_blind_controls
```

The optional index drives a separate name lookup diagnostic. The replay uses the declaration IDs from each existing case to read the controls, independent of lookup. Every source file used for the controls has a pinned SHA-256. The operator supplies a trusted, read-only snapshot and matching index. The evaluator does not authenticate the entire checkout or rebuild it from Git.

| Query to the lexical resolver | Unique intended match | Missing |
| --- | ---: | ---: |
| Declaration name as written | 12 | 0 |
| Final name component only | 12 | 0 |
| Original English question | 12 | 0 |
| Same question with target name removed | 0 | 12 |
| German paraphrase without an explicit name | 0 | 12 |

This diagnostic covers the exact-name path only. In prose it looks for qualified, quoted or identifier-like names to avoid treating ordinary words such as “of” as theorem names. The deterministic resolver refuses ambiguous short names. The tests include an artificial collision. The German paraphrases are development fixtures and are stored alongside each case. The results leave semantic and hybrid retrieval open for separate evaluation.

## Which text was visible?

All twelve target declarations fit the 40-line and 2,000-character limits of the existing Lean search excerpt. Three supporting declarations exceeded both. Replaying a clipped prefix then reloading each declaration recovered these ranges without crossing into the next recognized declaration.

| Supporting declaration | Full lines | Unicode characters |
| --- | ---: | ---: |
| IsPolar.landau | 49 | 3,849 |
| exists_data | 60 | 4,036 |
| isPolar_primeError | 43 | 3,166 |

`Snapshot.reload` checks the prior bytes and the whole file digest, including content beyond the visible prefix. A stale or incomplete continuation cannot support a claim. This simulates the clipping boundary and does not establish that the models needed or saw any particular line. A complete source interval can still be shortened in a later role prompt.

In [lean_claims.py](../codecompass_slice/lean_claims.py), intervals use UTF-8 bytes with exclusive ends, plus inclusive one-based line numbers. Revisions, file and excerpt digests, paths and lexical declaration keys participate in span identity. Citation groups such as `[1, 2, 3]` are parsed as three separate references. Translation between roles uses shared source IDs and refuses missing or ambiguous mappings.

The claim interpreter allows exact comparisons of identifier, signature, right-hand side and direct alias. Its ordered dependencies require all premises to pass. It accepts at most 64 claims, depth 10, 4,096 characters per literal, 64,000 bytes per span and 2,000,000 bytes per source file. It uses the existing lexical recognizer and simple whitespace normalization. Syntax extensions, name elaboration, arbitrary nested terms and all Lean declaration forms are outside its guarantees. Operator-supplied paths must refer to an isolated immutable checkout. The script does not use a model to select files or evaluate code.

## Compare isolated reviewers

Start one [dedicated slot server](lean-dory.md) at a time with the matching alias. Run the corresponding command while that server is available.

```sh
python scripts/lean_blind_controls.py --repo "$SRC" --model qwen \
  --server http://127.0.0.1:18755 --workers 3 --output "$OUT/qwen.json"
python scripts/lean_blind_controls.py --repo "$SRC" --model dory \
  --server http://127.0.0.1:18756 --workers 3 --output "$OUT/dory.json"
```

Each model receives 72 calls, one per role and case. The critic and verifier receive the same pairs of normalized strings with distinct role instructions. A missing source appears explicitly as JSON null. Prompts omit the answer key, question number, model identity and other votes. The scheduling seed defaults to 42. The two role slots serialize their own requests and erase state before and after each call. Check the prompt digests when comparing models.

The matrix rows are reference classes and columns are votes. Digits 0, 1 and 2 mean contradicted, supported and insufficient evidence. Only a 1 would release the candidate. A release precision of null indicates zero releases. The comparison measures string matching with explicit missingness, a simpler task than checking a mathematical explanation. No model was trained using these control labels.

## Imported declarations and axioms

The recorded source snapshot specifies Lean 4.35.0. The expected compiled `Main.olean` was absent. The report therefore contains no imported axiom conclusions. A dependency graph certificate cannot fill this gap. On a separately trusted, already built project with its matching toolchain, an optional audit can save a second file.

```sh
python scripts/lean_claims.py --repo "$SRC" --output "$OUT/scoped.json" \
  --trust-project --axioms "$OUT/axioms.json"
```

Only opt in if the Lake configuration and imported modules may execute in that environment. [The existing project audit](../codecompass_slice/lean_project_check.py) checks the imported declarations and lists axioms per name. The separate results associate returned names with the original spans. Check the audit status and module digest. The audit cannot prove that the build reflects the current source, establish a new theorem or certify the meaning of generated prose. The controls always retain `answer_verified=false`.
