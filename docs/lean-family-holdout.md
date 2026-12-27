# Independent lexical holdout on Lean core

The [recorded run](lean-family-holdout.json) used [Lean 4.19.0](https://github.com/leanprover/lean4/tree/6caaee842e9495688c1567e78c0e68dbb96942aa/src/lean/Init/Data) instead of the GRH development project. Before evaluation we fixed three families, the sample size, the selection procedure and the hashes of the existing [lexical checker](../codecompass_slice/lean_claims.py) and symbol parser. Neither component was tuned on the results.

| Core family | Eligible headers | Sampled | Exact matches recognized | Changes rejected | Missing evidence recognized |
| --- | ---: | ---: | ---: | ---: | ---: |
| List | 217 | 12 | 12 | 12 | 12 |
| Option | 93 | 12 | 12 | 12 | 12 |
| Int | 55 | 12 | 12 | 12 | 12 |
| Total | 365 | 36 | 36 | 36 | 36 |

**108 of 108 lexical decisions matched the reference.** There were 36 declarations, with three related probes per declaration. This is a regression test for exact header comparison on a different source tree. No language model, retrieval system, generated explanation or GRH proof was evaluated. These numbers cannot predict how well a reviewer will understand mathematical prose.

## Selection and blinding

The sampler independently reads raw lines in each family's `Lemmas.lean`. It selects plain theorem identifiers, optional simple attributes and a complete header ending before a single assignment delimiter on the same line. At least one whitespace-delimited comparison operator is required. Lines with comments or double quotes are excluded. This narrows the sample to an easy-to-parse subset. Multi-line headers, arbitrary syntax, alternative equivalent formulations and recognition of theorem names from natural language remain outside this test.

Each candidate is ranked by SHA-256 over the fixed seed, family, source line and name. The first twelve per family are used once, without subsequent skips or replacements. The reference header is derived by whitespace normalization before calling the checker. A negative probe changes the last comparison operator. A missing-evidence probe withholds the span while keeping the original claim. Meaning-preserving rewrites can still differ literally.

The subject receives an opaque span ID, a signature claim and the visible span map. The gold label, variant and family assignment are kept out of the decision call. The evaluator rejoins labels after collecting all decisions in deterministic shuffled order. The source path itself can reveal the family. Blinding here concerns the expected vote. The test is now public and should be treated as a regression fixture in future work.

## Independent compiler check

A trusted Lean binary loaded the installed `Init` environment in an empty temporary directory and ran `#check` and `#print axioms` on all 36 imported names. Fourteen declarations required no axioms, fifteen used only `propext`, six used `propext` and `Quot.sound`, and one also used `Classical.choice`. The report records the individual lists and hashes of the type-check messages. No raw source, theorem text or proposed mutation is included.

This probe checks existence and axiom dependencies in the compiled environment. It does not rebuild Lean, prove equivalence of the source and build, type-check the mutations or establish the mathematical correctness of the prose. The separate GRH project's required compiler and build are unaffected.

## Replay

Use an already trusted Lean 4.19.0 distribution including the matching sources and compiled core library. The script runs the executable at the supplied prefix. It refuses changed checker and source digests and checks the compiler revision. Run from the repository root with a fresh output filename.

```sh
python scripts/lean_family_holdout.py --trusted-prefix "$LEAN419" --output holdout.json
python -m unittest tests.test_lean_family_holdout
```

The [script](../scripts/lean_family_holdout.py) requires only Python's standard library and local CodeCompass modules. Compiler probe errors stop the run. A missing span during scoring remains in the denominator. The command performs no downloads.
