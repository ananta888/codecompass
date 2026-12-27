# Ananta source inventory and XERJ decision

**Decision for this repository.** Retain the [local symbol pilot](xerj-lean.md) as an optional measurement tool. Keep normal retrieval unchanged. The pilot provided no additional top-five target hits. Reconsider a worker-only candidate source after an independent test measures incremental coverage and the host enforces authorization. The standalone experiment grants no deployment rights.

## Evidence boundary

The [machine-readable inventory](xerj-architecture.json) records paths, lines, AST predicates, related tracks and candidate host tests for [Ananta revision a4c8b17](https://github.com/ananta888/ananta/tree/a4c8b17e977c7e9e0abaa06d3e428cc8dde302a0). The commit ID resolved on GitHub. Both the exact archive checksum and its revision comment are required. The CLI reads selected members only, without extracting files, executing host code or contacting services. A regenerated ZIP with different bytes requires an independent review and a new pin.

```sh
python scripts/xerj_architecture.py "$ANANTA_ZIP" | cmp docs/xerj-architecture.json -
python scripts/xerj_architecture.py "$ANANTA_ZIP" --path vector
python -m unittest tests.test_xerj_architecture
```

All 51 static predicates matched across 13 groups. Each group in the report points to an existing host test file with discovered test functions. Only the local inventory checks were run here. Registration statements and syntactic calls cannot prove live routing, feature settings, permissions, service availability or deployment. The observations are tied to the source revision above.

## Entry points and reusable components

| Group | Evidence in the pinned snapshot | Consequence for an adapter |
| --- | --- | --- |
| http | The bootstrap registers the blueprint. POST `/api/codecompass/retrieve` calls the canonical service at `agent/routes/codecompass_retrieve.py` line 88. | Reuse the HTTP boundary for n8n. An actual n8n workflow was not tested. |
| mcp | The MCP registry declares `codecompass.retrieve`. Its handler calls `retrieve_from_tool_args` at line 228. | Keep backend credentials and index names out of MCP parameters. |
| worker | The worker checks its core tool registry. The agent dispatch table registers search and retrieve. Both handlers invoke the canonical tool-argument method at lines 343 and 290. | Exercise both registrations and their worker capability checks together before deployment. |
| authorization | The HTTP boundary calls request authorization and capability resolution. The canonical service rejects missing capabilities and calls `verify_retrieval_capability` at line 751. | Require scope intersection before any lookup. Test absent, expired and cross-project capabilities in the host. |
| orchestration | The service calls scope resolution, planner, signal search, hybrid merge, scope matching and budgeting at lines 182, 193, 230, 270, 288 and 338. | Keep one control path. An optional source must enforce scope before sending the query and after receiving IDs. |
| exact | The default exact adapter calls KnowledgeIndex `search_records`. The ranking implementation calls `score_record`. | Protect exact identifiers and the current source identity. |
| graph | The default graph adapter calls the scoped graph service, which resolves a graph store and expands candidates. | Keep authoritative local graph nodes. Require explicit provenance on external links. |
| vector | The module singleton is created without arguments at line 896. Its default vector method returns an empty list at line 869. A separate factory can resolve Qdrant and a vector store can call `query_points`. | An actual Qdrant query from the default agentic singleton is unproven. Measure a configured backend separately. |
| fusion | Worker hybrid retrieval calls `merge_rank_candidates` before reranking. | Choose one unmerged channel or one upstream fused result set. Deduplicate by bound source identity. |
| sira | The profiled SIRA provider has baseline search and SIRA retrieval paths. Its service adapts results through `SiraHybridAdapter`. | Reuse channel conventions and rollout controls. Activation on this agent path remains unverified. |
| source_policy | Profiles build source policies. The source contract resolves selection, identity and citations. Its tuple lists repo, artifact, task_memory, wiki, open_notebook and curated_wiki. | No approved external reference type is present in that tuple. Reject requests for that type until host-side authorization, identity, citations and scope checks are implemented. |
| wiki | The Wiki index service calls a dedicated hybrid merge function. | Preserve Wiki authority and avoid treating an external pack as a local Wiki record. |
| ranking | RAG service and hybrid orchestrator call the hybrid source ranking wrapper, which constructs UniversalSourceRanker. | Reuse it for eligible source ranking. Do not assume the default agentic route reaches this wrapper. |

## Existing work and ownership

The inventory preserves the exact paths and self-reported statuses of eight tracks. An archived file alone does not demonstrate completion.

| Track | Keep in the existing track | XERJ-specific delta |
| --- | --- | --- |
| SIRA | Lexical expansion, profiling and rollout | Test a separate optional channel against baseline and SIRA. |
| Qdrant | Collection lifecycle, backend and vector compatibility | Report whether vector retrieval was actually configured. |
| Agent work efficiency | Trace accounting and work attribution | Add incremental search, indexing and evidence costs once. |
| Self-development | Task routing and review authority | Only allow explicitly approved reference examples in a later pilot. |
| Universal ranking | Deterministic source scoring | Preserve provider provenance through deduplication. |
| Context tool provider | Budgeting and context presentation | Supply verified IDs and distinct trust labels. |
| Retrieval profiles | Source selection and permissions | Add a separately authorized reference type before enabling any external corpus. |
| XERJ evaluation | Decision, tests, safety and rollback | Maintain a versioned opt-in adapter and publish negative results. |

## Alternatives and remaining gates

- Retain the local baseline when disabled, unauthorized, stale or unavailable. A missing caller capability must deny the request before invoking any provider.
- The standalone lexical pilot is the only exercised XERJ alternative. A full hybrid replacement would need an independent benchmark, compatibility review and migration plan. External corpus packs require a separate registry, integrity, authorization and license decision.
- For rollback, stop the test process and retire the scoped key. The current CodeCompass runtime has no dependency on the pilot. No host configuration or Ananta files were changed.
- Archive checksums establish byte equality with the observed snapshot. No signing key, signed tag, repository signature, attestation or corpus authorization was independently verified. Ananta's license documents describe AGPL-3.0-or-later and separate commercial terms. The report stores file digests only. No commercial agreement, third-party redistribution rights, pack license, private repository access or provider credentials are inferred.
- Host-side runtime smoke tests, verified isolation, source-type implementation, signed provenance and multi-tenant rollout remain open. No Reader-1 access was needed for this audit.
