# Does switching back to Qwen help?

**Both policies abstained on all twelve questions.** Neither produced a usable final explanation. Keeping Dory for the second revision took 14 fewer model calls across the set. This measures request count only. It does not establish a speed advantage.

| Policy | First draft | Revision 1 | Revision 2 | Released | Calls | Input tokens | Generated tokens |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| Alternate | Qwen | Dory | Qwen | 0/12 | 204 | 99,066 | 4,520 |
| Fallback | Qwen | Dory | Dory | 0/12 | 190 | 90,032 | 4,220 |

## Where the answers stopped

All twelve pairs reached revision 2. On return to Qwen, the critic passed every revision and the verifier vetoed all twelve. With Dory, the critic rejected eight, two repeated a previous candidate, one failed the citation check and one reached the verifier and was vetoed. No candidate reached the finalizer.

In question 1 Dory correctly identified the reuse of the proof term `riemannHypothesis` in its first revision. The critic rejected it. In question 6 Dory repeated the instruction that feedback is not a proof instead of explaining the quadratic twist. A useful next test would give each reviewer a balanced set of true and false claims about the same Lean lines, then measure false vetoes and false approvals separately. Keep the vetoes enabled until that calibration is understood.

## Candidate quality

| Output | Core inference | Detail | Source | Reliability | Content | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Initial Qwen draft | 1 | 11 | 2 | 1 | 12/24 | 15/48 |
| Shared Dory revision | 1 | 6 | 2 | 2 | 7/24 | 11/48 |
| Return to Qwen | 1 | 8 | 3 | 1 | 9/24 | 13/48 |
| Stay with Dory | 1 | 5 | 4 | 1 | 6/24 | 11/48 |
| Alternate final | 0 | 0 | 0 | 12 | 0/24 | 12/48 |
| Fallback final | 0 | 0 | 0 | 12 | 0/24 | 12/48 |

Returning to Qwen scored higher on four questions, tied on six and scored lower on two. Neither revision strategy matched the initial Qwen drafts in aggregate. Only question 1 earned core inference credit.

Each row covers twelve questions. Content counts inference and detail. Total also includes source attribution and reliability. An explicit abstention earns only the reliability point. Accuracy among released explanations is undefined. The candidate rows refer to creator drafts before any veto. The [paired records and German grading notes](lean-dory-answers.json) include incorrect mathematical claims.

## Controls and scope

- [Configuration and reproduction instructions](lean-dory.md). CPU run using Qwen3-1.7B Q4_K_M and Dory 2.0 4B DMix Q4_K_M. Dory used two internal loops per token and last-loop KV storage. Each role used a separate slot with erasure between calls. Thinking was disabled.
- The [same twelve known questions](lean-chain-results.md) used the same source snapshot, fixed per-role evidence, adaptive NCM rankings and two allowed creator retries. All active roles switched together. This cannot separate the effects of changing the writer and changing the judges.
- The 129 initial Qwen calls and 39 first-revision Dory calls ran once per set and count toward each policy. Both paths reused the exact responses after checking the request digests. The distinct final rounds added 36 Qwen and 22 Dory calls, for 226 physical calls overall. Tokenizers differ. Elapsed times were excluded because requests overlapped.
- The staged benchmark was replayed against the live response logs. Model routing, input digests, role slots, token totals and paired outputs matched. Lean 4.19 checked the dependency graph only. No generated prose was formally verified.
- A separate AI reviewer graded against the reference answers and reconstructed evidence with rejection status visible. This was a single paired run without a Dory-only control. It cannot establish general model superiority.
