# Lean graph evidence for semantic questions

Call `expand_evidence(root, store, hits, limit=5, sources=sources)` when the named Lean search has no unique seed. The caller supplies an ordered list of semantic matches. Each match has a Lean declaration ID, numeric score and optional lists of domains and concepts. Pass the request's QuerySources instance to share its digest checks, source cache and stale-file warnings. A direct call without sources constructs a verified reader from the indexed file records.

The search examines at most 20 input hits, selects up to four initial declarations and reserves room for related passages. A limit of five permits three starting points. Direct dependencies and consumers come first, followed by another forward step from a dependency when space permits. A reachable declaration shared by several seeds gets priority over single-seed candidates. Remaining disconnected hits can fill unused positions. The search caps adjacency scans at 48 edges per direction per visited declaration, considers at most 32 passages and returns at most ten rows. Each passage ends before the next indexed Lean declaration and is capped at 40 lines and 2,000 characters.

| reason | Meaning of via |
|---|---|
| semantic_seed | No parent. This declaration matched the semantic search. |
| reference | The parent refers to this declaration. |
| shared_reference | Several starting points reach this dependency. The first matching parent is shown. |
| referenced_by | This declaration refers to the parent. |

All rows carry heuristic=true. These are lexical edges and ranked semantic matches. An elaborated Lean dependency would need separate verification. The existing named search retains its exact seed behavior. The score belongs to the semantic match and is null for graph-only rows. Domains and concepts are attached only when supplied for that declaration. seed_ids identify the starting points behind each result.

Each result includes file, line_start, line_end, text, truncated and the SHA-256 digest of the complete indexed file. A missing, changed or unverifiable source cannot supply evidence or bridge to another declaration. The old index remains unchanged.
