# Lean evidence cards

Run from the checkout with a trusted source tree. Put the index outside it.

```sh
python -m codecompass_slice index --repo "$SRC" --index /tmp/lean-index.json
python -m codecompass_slice query --repo "$SRC" --index /tmp/lean-index.json \
  --limit 5 --question "Explain why riemannZeta_eq_zero_re needs no second proof." --lean-prompt
```

MCP codecompass.query accepts the same option as `lean_prompt: true`. Send only the messages to a chat model. Keep citations alongside the reply for inspection. Empty messages and warnings mean that no usable prompt was built. Reindex changed sources or disambiguate the question. No inference or external request runs here. Treat repository comments as untrusted input and keep model tools disabled.

Ordinary queries retain lean_evidence and add lean_context when available. Up to ten ordered cards contain at most 620 characters each plus numbering. The first is a candidate target. Each card identifies the file digest, declaration, scanned line range, adjacent documentation and first lexical mentions of selected names. The scanner inspects up to 160 lines. Long proofs may show only their beginning and end. Comments can replace supporting statements. The hints are German and heuristic. A name match can be shadowed, a comment can be wrong, and a displayed excerpt can omit assumptions. Check the original lines before relying on a conclusion. No Lean elaboration or proof certification is performed.

## Development comparison

Source lsernau/grh-lean at 72fead102f663d5c7a407964a13dc0cf9d977207, grh-compact/src. Same 12 named questions, same ordered declaration IDs, same system prompt and Qwen3-1.7B Q4_K_M, llama.cpp b13727, greedy, seed 42, thinking disabled, output capped at 235 tokens. Raw 620-character prefixes versus cards. Input tokens fell from 11195 to 7849. Manual unblinded scores for central inference, detail, citation and reliability changed from 1/11/1/0 to 2/11/3/1 out of 12 each. Three completions hit the cap versus one previously. A separate stricter prompt scored 0/6/2/5 and was discarded. This is a small development set with known questions. It cannot establish general improvement. Use the source map for review, especially for inequalities and reflection arguments.

## Proof chains

Use CLI `--lean-chain` in place of `--lean-prompt` or MCP `lean_chain: true` to select `lean_chain.text`. The unabridged query JSON keeps both the earlier `lean_context` and a `codecompass.lean_chain.v1` object. Python callers can use `SliceQueryService.query(question, limit=5)`. The analysis works on indexed Lean sources with the standard library alone.

For `have h := alpha` followed by `exact beta h`, the first step binds h. The second refers to beta and explicitly depends on the first step. For `theorem result : Goal := f x`, the statement describes Goal. The term applies f to x. Goal contributes no proof edge just by occurring in the statement.

- `nodes` preserves the selected card numbers, file SHA-256, path, inclusive declaration range, comment lines, statement, body excerpts and local steps. Source lines and card numbers start at 1. Within each node, step indices start at 0.
- `depends` links to earlier local binders. `sources` links to other cards mentioned in the body. `matches` distinguishes names and suffix candidates. Simple terms expose the function and matched argument cards under `application`. Local indices and source numbers belong to different spaces.
- `uses` collects body references. `order` is a depth-first postorder from card 1. Siblings need not depend on each other. A cycle raises a warning and invalidates a topological interpretation. Unreachable cards remain inspectable.
- The model sees at most 2600 characters of selected explanations, step fragments and comments. The analysis considers up to 10 cards, 160 lines and 96 stored steps per declaration. Ellipses indicate abbreviated material. Inspect the original source for exact notation. Warnings cover detected holes, ambiguous matches, cycles, scan limits and unavailable terms. An empty warning list does not guarantee completeness.
- All chains are heuristic and carry `verified=false`. Name resolution, local scopes, elaborated terms, tactic subgoals and implicit arguments can differ from this static view. Automation may ignore a supplied rule. No new axioms or mathematical conclusions are derived from comments. The prompt does not certify the underlying theorem.

See [Qwen replay and results](lean-chain-results.md).
