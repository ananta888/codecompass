# Hierarchical Lean evidence and recursive selection

This is an experimental, NCM-inspired coarse-to-fine representation and an RLM-style bounded inference loop. The optional original mode uses a trained NCM tokenizer for field ordering. Qwen writes the explanations. The model can select evidence and request child nodes through a restricted interface. It cannot run Python, invent source text, browse the filesystem or execute Lean tactics. The text it ultimately generates can still be wrong.

## Mini harness

With the [local Qwen server](lean-chain-results.md) running, an index and Lean on PATH, use

```sh
python -m codecompass_slice mini --repo "$SRC" --index /tmp/lean-index.json \
  --question "Explain New.grh using the prime error bound and analytic criterion." \
  --ncm auto --server http://127.0.0.1:18755 --pretty
```

The mini entry point enables recursive selection, the structural certificate and four answer stages. The MCP host can set CODECOMPASS_MINI_SERVER to the same loopback URL and call codecompass.query with lean_mini set to true and ncm set to a mode below. This sends source excerpts to the configured model. Neither the executable nor the server address is a tool argument.

| Mode | Policy |
| --- | --- |
| native | The built-in hierarchy presents fields in source-card order. No neural codec needed. |
| original | The official TinyStories VQ-VAE encodes the question and supporting fields. Missing or incompatible assets abort the run. |
| auto | The mini default uses native for direct terms or graphs with fewer than three reachable nodes. Otherwise it attempts original and records a fallback if unavailable. |

The JSON reports the requested mode, selection, reason, field scores and model decisions. An immediate alias short-circuits the selector. The codec scores field candidates by multiset Jaccard overlap of (level, code) pairs over the first 128 BPE tokens. Each level keeps a prefix proportional to the non-padding length. The similarity formula is specific to CodeCompass. It reorders field options within a source and never replaces formal text or changes its citation ID. TinyStories is trained for stories. Similar codes need not imply equivalent mathematics.

### Original example and assets

Use a separate trusted checkout of [HazyResearch/ncm](https://github.com/HazyResearch/ncm/tree/d1acbf2acbac25a790b6c178a9aad1a7e32580a4) and its Python dependencies. The checkout executes code and opens serialized assets. The adapter checks hashes of the required weights and BPE files. CodeCompass does not download assets at query time.

```sh
git clone https://github.com/HazyResearch/ncm.git ../ncm
git -C ../ncm checkout --detach d1acbf2acbac25a790b6c178a9aad1a7e32580a4
export CODECOMPASS_NCM_ROOT="$(cd ../ncm && pwd)"
python -m venv ../ncm-venv
export CODECOMPASS_NCM_PYTHON="$(cd ../ncm-venv && pwd)/bin/python"
"$CODECOMPASS_NCM_PYTHON" -m pip install -r ../ncm/requirements.txt
../ncm-venv/bin/hf download hazyresearch/ncm-checkpoints --include 'tinystories/*' --local-dir ../ncm/artifacts
NCM_DEVICE=cpu python scripts/ncm_example.py --trusted-checkout "$CODECOMPASS_NCM_ROOT"
```

The smoke test runs the upstream generate.py with its tokenizer and generator at seed 7. It checks all twelve trajectory levels. The Lean harness uses the tokenizer only. The recursive controller is a bounded implementation specific to CodeCompass. It implements neither the general-purpose Python REPL nor unrestricted recursive subtasks of [the upstream RLM library](https://github.com/alexzhang13/rlm).

## Usage

Use the [existing index](lean-context.md) and a trusted Lean 4 executable on PATH. With SRC pointing at the Lean source root, run

```sh
python -m codecompass_slice query --repo "$SRC" --index /tmp/lean-index.json \
  --limit 5 --question "Explain why riemannZeta_eq_zero_re needs no second proof." \
  --lean-recursive --pretty
```

Without a model the command prepares chat messages, a citation map, a hierarchy and a structural certificate. MCP `codecompass.query` has the equivalent boolean `lean_recursive`. MCP never imports the Lean project or runs Lake. Its separate lean_mini option requires host opt-in for inference. Ordinary queries keep their existing behavior.

For model-directed selection and a final answer, append `--local-qwen http://127.0.0.1:18755` to the CLI invocation. Only a loopback llama.cpp server accepting Qwen3 ChatML is supported. This sends source excerpts to the explicitly selected local service. Use a trusted service. The network client follows no redirects. From Python, `recursive_prompt(reply, choose=callback, depth=2, budget=5)` accepts a model callback taking chat messages and a list of allowed digits. The callback returns one digit as a string.

## How evidence moves

1. The source query keeps the existing declaration ranking. Each node has a role, overview, selectable comment, statement or term, child IDs and file coordinates. Comments are labeled as such. They may be wrong.
2. Before any selection, Lean checks a generated certificate of graph invariants over bounded integers. It requires children before parents, reachability from the root, backward local edges and coverage of references by steps. The schema rejects extraction warnings, holes and malformed references. No project or model text is interpolated into the proof. A failed or unavailable check blocks inference.
3. Starting at the target, the controller asks the model which field helps the current parent. Codes 0–2 select the available fields in order. Adding 5 requests recursive inspection of the selected node's dependencies. A grammar constrains the response. Invalid choices fall back to the first field with no further expansion and are recorded. An immediate alias receives only its term and direct evidence. Without a callback the traversal chooses the first field and expands within budget.
4. Traversal visits a node at most once. The default allows five nodes, depth two and at most four selector calls plus one answer. The final context has a 2350-character cap. The audit flags missing or unknown numeric references and counts words. It cannot establish that an answer follows from the references.

## Checking original declarations

The certificate checks only the graph that was extracted. It cannot establish that extraction was correct. For an explicitly trusted project, use its own pinned toolchain and build all dependencies first. Lake and imports can execute code. A separate command audits compiled declarations.

```sh
python -m codecompass_slice.lean_project_check --project "$PROJECT" --module Main \
  --trust-project riemannHypothesis riemannZeta_eq_zero_re
```

Alternatively append `--trust-lean-project Main` to the recursive CLI query when SRC is the project's src directory. The audit of the reachable declarations must pass before selection. Use the separate command for explicitly qualified names if the static names omit a namespace. The audit records signatures, module digest and transitive axiom lists. Its allowlist is Classical.choice, Quot.sound and propext. Missing compiled files, unresolved declarations and unexpected axioms block this mode. This is inspection of a trusted compiled environment, not source freshness checking, a full rebuild or a verification of prose.

[Experiment, results and replay](lean-recursive-results.md)

## Optional answer stages

Append `--multistage` to a recursive CLI query with `--local-qwen` or to the recursive benchmark. The harness keeps the retrieved sources fixed. It requests a premise, a proposed inference and a short source check in separate calls with up to 88 output tokens each. The same model then writes the final answer in up to 235 tokens. The final prompt asks for two sentences. Each stage sees the original evidence. Intermediate notes are labeled unverified. Empty or overlong notes, partial generations, ChatML control prefixes and missing or out-of-range numeric citations are excluded from later inputs. The JSON records which notes were retained. This filter checks the form of citations, not their meaning. Self-review by the same model cannot replace formal verification.

## Was „rekursiv“ hier genau bedeutet

Beim allgemeinen RLM liegt der Kontext außerhalb des Modellfensters. Das Modell kann in einer isolierten Arbeitsumgebung Teile davon auswählen und neue Aufgaben an weitere Modellaufrufe geben. Ein Unteraufruf kann seine eigene Arbeitsumgebung haben. Siehe [Originalarchitektur](https://github.com/alexzhang13/rlm/blob/main/rlm/docs/architecture.md).

Bei CodeCompass ist der externe Kontext ein gerichteter Graph aus benannten Lean-Stellen. Die Aktion des Modells besteht darin, eine Textstelle auszuwählen und gegebenenfalls ihre Unterbelege anzufordern. Der Controller ruft die Auswahlfunktion dann erneut auf. Dadurch kann sich das Modell beispielsweise vom Spezialfall über den allgemeinen Satz bis zur verwendeten Voraussetzung bewegen. Der Controller speichert Quellen statt frei erfundener Zwischenbeweise.

Ein Beispiel aus dem Test ist die Frage nach der Einschränkung auf primitive Charaktere. Der erste Schritt besteht darin, die Anwendung des allgemeinen Satzes auf denselben Modul und Charakter zu erkennen. Für die Frage nach dem Beweis des allgemeinen Satzes kann die Auswahl noch eine Ebene weitergehen. Diese Ebene liefert die Halbebenenaussage und die Spiegelung. Die Primitivitätsannahme wird im unmittelbaren Term nicht explizit weitergegeben. Wer diese Rollen vertauscht, kann die passenden Lemmata zitieren und trotzdem eine falsche Antwort geben.

Die rekursive Auswahl darf in dieser Version weder neue mathematische Fragen frei erfinden noch ein Programm ausführen. Die vier Antwortphasen sind eine feste Folge. Eine freie RLM-Umgebung müsste gesondert getestet und isoliert werden. Mehr Aufrufe lohnen sich nur, wenn die zusätzliche Information den Schluss tatsächlich verbessert.
