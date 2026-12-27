# Mathematical concept recognition

`codecompass_slice.concepts.analyze(text)` is an offline Python function. It uses a fixed multilingual lexicon and has no access to benchmark answers, repository paths, indices or network services.

```python
from codecompass_slice.concepts import analyze

hints = analyze("¿Dónde están los ceros de la función zeta?")
assert hints["concepts"] == ["zero", "zeta"]
assert hints["domains"][0] == "math/number_theory/analytic_number_theory"
assert "zeros" in hints["terms"]
```

All three fields are lists of strings. Concepts are canonical English labels in discovery order. Domains include each recognized branch and its ancestors. Greater depth takes precedence, followed by the number of distinct concepts and the alphabetical path. Terms are deduplicated lowercase components for retrieval, including common Lean and Mathlib spellings. Keep the original question for exact identifiers and use these terms as additional signals.

The recognizer splits qualified names, camel case, acronyms and underscores, normalizes accent variants, and matches phrases in English, German, French and Spanish. It also recognizes selected German compounds and mathematical notation. The lexicon covers analytic number theory, complex and real analysis, measure theory, linear algebra, geometry, probability, inequalities, combinatorics, logic and Lean proof vocabulary. Families overlap. For example, a statement about a determinant in Lean can activate both linear algebra and proof tooling.

Only the first 4,096 characters are processed. A bounded cache holds immutable results for up to 4,096 inputs. Callers receive fresh lists. Run `python -m unittest tests.test_concepts` to check multilingual behavior and hierarchy ordering.

## Interpretation and limits

A recognized term gives a retrieval hint. It does not establish a theorem, a code dependency or a mathematical equivalence. Terms such as “field” and “rank” are weak in isolation and generally require context. Compound handling is explicit, so unsupported inflections and uncommon spellings can be missed. The recognizer does not resolve negation, quantify confidence or disambiguate every use of a word. Review retrieval quality independently before changing ranking weights.
