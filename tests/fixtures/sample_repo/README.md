# samplecalc fixture

Deterministic sample repository for the CodeCompass vertical-slice tests.

Rules for this fixture (see AGENTS.md fixture policy):

- No volatile content: no timestamps, random IDs or environment-specific paths.
- Tests assert on stable structure (symbol counts, edge identities, ranking).
- Keep the repository small; add new modules only with matching test updates.
