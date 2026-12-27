# Reproduce the paired review trial

Use the [pinned models, runners, Lean source and graph index](lean-dory.md). Run from the repository root in a private directory for outputs, with a working Lean toolchain. Each input path below must be fresh. Start the model for each stage on its documented port. Use the same frozen source checkout throughout.

```sh
umask 077
export CODECOMPASS_LEAN_REVIEW_V2=1
unset CODECOMPASS_THIRD_TEMPERATURE CODECOMPASS_ROLE_ROUTES
run_stage() {
  python scripts/lean_dory_benchmark.py --repo "$SRC" --index "$INDEX" --workers 3 "$@"
}
# Qwen
run_stage --stage initial --output "$OUT/initial.jsonl"
# Dory
CODECOMPASS_ROLE_TRACES="$OUT/traces" run_stage --stage fallback \
  --previous "$OUT/initial.jsonl" --output "$OUT/fallback.jsonl"
# Qwen, both continuations from the same saved prefix
CODECOMPASS_ROLE_TRACES="$OUT/traces" run_stage --stage alternate \
  --previous "$OUT/fallback.jsonl" --output "$OUT/pairs.jsonl"
CODECOMPASS_THIRD_TEMPERATURE=0.8 CODECOMPASS_ROLE_TRACES="$OUT/warm" run_stage --stage alternate \
  --previous "$OUT/fallback.jsonl" --output "$OUT/warm.jsonl"
python scripts/lean_review_report.py docs/lean-dory-answers.json "$OUT/pairs.jsonl"
python scripts/lean_review_report.py docs/lean-dory-answers.json "$OUT/warm.jsonl"
```

The creator uses 0.6 by default. Only its third draft uses the optional override. A model's internal recurrent passes have no connection to this external turn number. The critic and verifier use zero temperature. Enhanced review permits an explicit insufficient-evidence vote and retains rejected drafts for analysis. To use the mode in a single role configuration set the creator options to `{"retries":2,"evidence_review":true,"third_temperature":0.8}`. The experiment leaves memory and adapters off.

For the easier three-class lexical control, run once per corresponding server.

```sh
python scripts/lean_blind_controls.py --repo "$SRC" --model qwen --server http://127.0.0.1:18755 --output "$OUT/qwen.json"
python scripts/lean_blind_controls.py --repo "$SRC" --model dory --server http://127.0.0.1:18756 --output "$OUT/dory.json"
```

Keep full request logs and trace directories private. See [training gates](lean-training-gates.md) for deduplication, [teacher references](lean-teacher-targets.md) for targets absent from sampled answers, and [domain overlays](lean-overlays.md) for the separate lexical experiment. A held-out test must exclude source families used in fitting. The public twelve questions are development cases once their solutions have informed training.
