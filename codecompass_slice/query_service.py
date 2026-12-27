"""Query use cases on top of the indexed CodeCompass graph.

``SliceQueryService`` owns the read path: question -> kernel query parser ->
semantic/graph candidate lookup -> deterministic universal ranking -> bounded
evidence snippets and relations. All envelopes are plain JSON dictionaries so
the CLI, the MCP server and tests share one contract.
"""

from __future__ import annotations

from collections import deque
from pathlib import Path
from typing import Any

from ananta_codecompass.architecture_query import run_architecture_query
from ananta_codecompass.graph_store import CodeCompassGraphStore
from ananta_codecompass.query_parser import parse_codecompass_query
from ananta_codecompass.ranking import RankingCandidate, RankingInput, SourceRankerPort, UniversalSourceRanker
from ananta_codecompass.ranking.contracts import RankedCandidate
from ananta_codecompass.ranking.file_roles import classify_file_role

from .concepts import analyze
from .evidence import QuerySources
from .graph_evidence import expand_evidence
from .lean_chain import build_chain
from .lean_context import build_context
from .lean_evidence import evidence
from .manifest import language_for_path
from .retrieval import Retrieval, expand
from .semantic import SemanticIndex, explicit, fuse

QUERY_RESULT_SCHEMA = "codecompass.slice.query_result.v1"
NODE_RESULT_SCHEMA = "codecompass.slice.node_result.v1"

DEFAULT_QUERY_LIMIT = 10
MAX_QUERY_LIMIT = 50
MAX_QUERY_TERMS = 12
MAX_CANDIDATE_FILES = 40
MAX_SYMBOLS_PER_CANDIDATE = 12
MAX_SNIPPETS_PER_RESULT = 3
MAX_RELATIONS_PER_RESULT = 8
MAX_EDGES_PER_SYMBOL = 6
MAX_SEED_SYMBOLS_PER_TERM = 20
MIN_LEXICAL_TOKEN_LEN = 2
CENTRALITY_DEGREE_CAP = 8
SYMBOLS_PER_FILE_FOR_EDGES = 5
NEIGHBORHOOD_RESULT_SCHEMA = "codecompass.slice.neighborhood_result.v1"
DEFAULT_NEIGHBORHOOD_DEPTH = 2
MAX_NEIGHBORHOOD_DEPTH = 10
DEFAULT_NEIGHBORHOOD_MAX_NODES = 50
MAX_NEIGHBORHOOD_MAX_NODES = 500
VALID_NEIGHBORHOOD_DIRECTIONS = frozenset({"both", "outgoing", "incoming"})
FILE_NODES_KIND = "file"


class SliceQueryService:
    """Deterministic, bounded query surface over one indexed repository."""

    def __init__(
        self,
        *,
        repo_root: str | Path,
        index_path: str | Path,
        ranker: SourceRankerPort | None = None,
    ) -> None:
        self._repo_root = Path(repo_root)
        self._index_path = Path(index_path)
        self._store = CodeCompassGraphStore(index_path=index_path)
        self._index_id = self._identity()
        self._retrieval = None
        self._semantic = None
        self._default_ranker = ranker is None
        self._ranker = ranker or UniversalSourceRanker()

    def _identity(self):
        try:
            st = self._index_path.stat()
            return st.st_ino, st.st_mtime_ns, st.st_size
        except FileNotFoundError:
            return None

    def _refresh(self):
        identity = self._identity()
        if self._index_id != identity:
            self._store = CodeCompassGraphStore(index_path=self._index_path)
            self._retrieval = None
            self._semantic = None
            self._index_id = identity

    @property
    def manifest_hash(self) -> str:
        self._refresh()
        state = dict(self._store.load().get("state") or {})
        return str(state.get("manifest_hash") or "")

    def query(self, question: str, *, limit: int = DEFAULT_QUERY_LIMIT) -> dict[str, Any]:
        """Rank repository files for a question and attach bounded evidence."""
        normalized = str(question or "").strip()
        bounded_limit = _clamp(int(limit), lower=1, upper=MAX_QUERY_LIMIT, default=DEFAULT_QUERY_LIMIT)
        if not normalized:
            return self._empty_envelope(limit=bounded_limit, warnings=["empty_query"])

        self._refresh()
        if self._retrieval is None:
            self._retrieval = Retrieval(self._store.load())
        lookup = self._retrieval
        sources = QuerySources(self._repo_root, lookup.digests)
        expanded = expand(normalized[:4096])
        terms = _query_terms(parse_codecompass_query(expanded))
        hits_by_file, signals, ambiguous = lookup.lookup(expanded, MAX_CANDIDATE_FILES)
        query = normalized[:4096]
        semantic_hits = []
        metadata = analyze(query)
        named = explicit(query, lookup)
        if self._default_ranker and not named and lookup.rows:
            if self._semantic is None:
                self._semantic = SemanticIndex(lookup, self._store.load())
            semantic_hits, metadata = self._semantic.search(query)
            if semantic_hits:
                weight = 0.76 if metadata["concepts"] and len(query.split()) >= 5 else 0.32
                hits_by_file, signals = fuse(lookup, hits_by_file, signals, semantic_hits, MAX_CANDIDATE_FILES, weight)
        candidates = self._build_candidates(hits_by_file=hits_by_file, sources=sources)
        revision = str(self._store.load().get("state", {}).get("manifest_hash") or "")
        ranking = self._ranker.rank(
            RankingInput(
                query=expanded if self._default_ranker else normalized,
                candidates=candidates,
                repository_revision=revision,
                index_digest=revision,
            ),
            top_k=MAX_CANDIDATE_FILES if self._default_ranker else bounded_limit,
        )
        results = []
        best = max(signals.values(), default=1)
        ranked_rows = list(ranking.ranked)
        semantic_paths = {lookup.rows[h["id"]]["file"] for h in semantic_hits}
        if semantic_paths:
            # The universal ranker intentionally drops all zero-overlap candidates.
            # Translations and paraphrases may have no literal overlap at all.
            missing = semantic_paths - {r.candidate.path for r in ranked_rows}
            for candidate in candidates:
                if candidate.path in missing and candidate.eligible:
                    role = classify_file_role(candidate.path, candidate.content_excerpt)
                    ranked_rows.append(
                        RankedCandidate(
                            candidate, 0.0, 0.0, role.role, role.confidence, role.reasons, (), candidate.path
                        )
                    )
        for ranked in ranked_rows:
            entry = self._result_entry(ranked, hits_by_file=hits_by_file, sources=sources)
            entry["ranker_score"] = ranked.score
            if self._default_ranker:
                alpha = 0.25 if semantic_hits and metadata["concepts"] else 0.55
                entry["score"] = round(alpha * ranked.score + (1 - alpha) * signals[entry["path"]] / best, 8)
                if entry["path"] in semantic_paths:
                    entry["matched_signals"]["semantic"] = [
                        h["id"] for h in semantic_hits if lookup.rows[h["id"]]["file"] == entry["path"]
                    ][:3]
            results.append(entry)
        if self._default_ranker:
            results.sort(key=lambda e: (-e["score"], e["path"]))
        results = results[:bounded_limit]
        lean = evidence(self._repo_root, self._store, normalized, bounded_limit, sources=sources)
        if semantic_hits and (not lean or not named):
            lean_hits = [h for h in semantic_hits if lookup.rows[h["id"]].get("language") == "lean"]
            if lean_hits:
                lean = expand_evidence(self._repo_root, self._store, lean_hits, bounded_limit, sources=sources)
        context = build_context(lean, sources) if lean else None
        warnings = []
        if metadata.get("warning"):
            warnings.append(metadata["warning"])
        if sources.stale:
            warnings.append("source_changed_reindex")
        if sources.unverified:
            warnings.append("legacy_index_reindex")
        if ambiguous:
            warnings.append("ambiguous_symbol")
        if not results and not lean:
            warnings.append("no_matching_evidence")
        return {
            "schema": QUERY_RESULT_SCHEMA,
            "question": normalized,
            "manifest_hash": revision,
            "ranking_version": ranking.ranking_version,
            "profile_id": ranking.profile_id,
            "repository_revision": ranking.repository_revision,
            "results": results,
            "lean_evidence": lean,
            "lean_context": context,
            "lean_chain": build_chain(context, sources),
            "warnings": warnings,
            "ambiguous_symbols": ambiguous,
            "stale_sources": sorted(sources.stale),
            "retrieval_version": ("hybrid.v3" if self._default_ranker else "custom"),
            "semantic": {
                **metadata,
                "explicit": named,
                "hits": [h for h in semantic_hits if lookup.rows[h["id"]]["file"] in {r["path"] for r in results}][
                    :bounded_limit
                ],
            },
            "diagnostics": {
                "bounded": True,
                "limit": bounded_limit,
                "query_terms": len(terms),
                "candidate_files": len(candidates),
                "files_read": len(sources.cache),
                "symbol_hits": sum(len(nodes) for nodes in hits_by_file.values()),
            },
        }

    def node(self, node_id: str) -> dict[str, Any]:
        """Return one graph node with its bounded incident edges."""
        self._refresh()
        normalized = str(node_id or "").strip()
        node = self._store.get_node(node_id=normalized) if normalized else None
        outgoing = self._store.outgoing_edges(node_id=normalized)[:MAX_RELATIONS_PER_RESULT] if node else []
        incoming = self._store.incoming_edges(node_id=normalized)[:MAX_RELATIONS_PER_RESULT] if node else []
        return {
            "schema": NODE_RESULT_SCHEMA,
            "node_id": normalized,
            "found": node is not None,
            "node": node,
            "outgoing": outgoing,
            "incoming": incoming,
        }

    def neighborhood(
        self,
        node_id: str,
        *,
        direction: str = "both",
        depth: int = DEFAULT_NEIGHBORHOOD_DEPTH,
        max_nodes: int = DEFAULT_NEIGHBORHOOD_MAX_NODES,
        edge_types: list[str] | None = None,
    ) -> dict[str, Any]:
        """Bounded breadth-first neighborhood around one graph node."""
        self._refresh()
        seed = str(node_id or "").strip()
        normalized_direction = str(direction or "both").strip().lower()
        if normalized_direction not in VALID_NEIGHBORHOOD_DIRECTIONS:
            raise ValueError("codecompass_slice_direction_invalid")
        bounded_depth = _clamp(depth, lower=1, upper=MAX_NEIGHBORHOOD_DEPTH, default=DEFAULT_NEIGHBORHOOD_DEPTH)
        bounded_max_nodes = _clamp(
            max_nodes,
            lower=1,
            upper=MAX_NEIGHBORHOOD_MAX_NODES,
            default=DEFAULT_NEIGHBORHOOD_MAX_NODES,
        )
        allowed = {str(item).strip().lower() for item in (edge_types or []) if str(item).strip()} or None
        seed_node = self._store.get_node(node_id=seed) if seed else None
        if seed_node is None:
            return {
                "schema": NEIGHBORHOOD_RESULT_SCHEMA,
                "node_id": seed,
                "direction": normalized_direction,
                "depth": bounded_depth,
                "nodes": [],
                "edges": [],
                "truncated": False,
                "warnings": ["node_not_found"],
            }

        visited: set[str] = {seed}
        frontier: deque[str] = deque([seed])
        collected_edges: dict[tuple[str, str, str, str], dict[str, Any]] = {}
        truncated = False
        for _ in range(bounded_depth):
            if not frontier:
                break
            next_frontier: deque[str] = deque()
            while frontier:
                current = frontier.popleft()
                steps: list[tuple[str, dict[str, Any]]] = []
                if normalized_direction in ("both", "outgoing"):
                    steps.extend(
                        ("outgoing", edge)
                        for edge in self._store.outgoing_edges(node_id=current, allowed_edge_types=allowed)
                    )
                if normalized_direction in ("both", "incoming"):
                    steps.extend(
                        ("incoming", edge)
                        for edge in self._store.incoming_edges(node_id=current, allowed_edge_types=allowed)
                    )
                for edge_direction, edge in steps:
                    edge_key = (
                        str(edge.get("source_id") or ""),
                        str(edge.get("target_id") or ""),
                        str(edge.get("edge_type") or ""),
                        str(edge.get("operation") or ""),
                    )
                    collected_edges.setdefault(edge_key, {**edge, "traversal_direction": edge_direction})
                    neighbor_id = edge_key[1] if edge_direction == "outgoing" else edge_key[0]
                    if not neighbor_id or neighbor_id in visited:
                        continue
                    if len(visited) >= bounded_max_nodes:
                        truncated = True
                        continue
                    visited.add(neighbor_id)
                    next_frontier.append(neighbor_id)
            frontier = next_frontier
            if truncated:
                break

        nodes = [
            node
            for node in (self._store.get_node(node_id=neighbor_id) for neighbor_id in sorted(visited))
            if node is not None
        ]
        return {
            "schema": NEIGHBORHOOD_RESULT_SCHEMA,
            "node_id": seed,
            "direction": normalized_direction,
            "depth": bounded_depth,
            "nodes": nodes,
            "edges": [collected_edges[key] for key in sorted(collected_edges)],
            "truncated": truncated,
            "warnings": [],
        }

    def architecture(
        self, query_type: str, seed: str, *, field: str | None = None, depth: int | None = None
    ) -> dict[str, Any]:
        """Run a whitelisted kernel architecture query with an FTS seed fallback."""
        self._refresh()
        return run_architecture_query(
            store=self._store,
            query_type=str(query_type or "").strip().lower(),
            seed=str(seed or "").strip(),
            field=field,
            depth=depth,
            fts_search=self._fts_seed_search,
        )

    def _fts_seed_search(self, term: str) -> list[dict[str, Any]]:
        rows = self._store.find_semantic_nodes(symbol=term, limit=MAX_SEED_SYMBOLS_PER_TERM)
        return [{"record_id": str(row.get("id") or ""), "symbol": str(row.get("symbol") or "")} for row in rows]

    def _empty_envelope(self, *, limit: int, warnings: list[str]) -> dict[str, Any]:
        return {
            "schema": QUERY_RESULT_SCHEMA,
            "question": "",
            "manifest_hash": self.manifest_hash,
            "ranking_version": None,
            "profile_id": None,
            "repository_revision": self.manifest_hash,
            "results": [],
            "warnings": warnings,
            "diagnostics": {
                "bounded": True,
                "limit": limit,
                "query_terms": 0,
                "candidate_files": 0,
                "symbol_hits": 0,
            },
        }

    def _build_candidates(self, *, hits_by_file, sources):
        candidate_paths = list(hits_by_file)
        degrees = self._symbol_degrees(hits_by_file=hits_by_file)
        candidates: list[RankingCandidate] = []
        for path in candidate_paths:
            if sources.lines(path) is None:
                continue
            hit_rows = hits_by_file.get(path, [])
            symbols = tuple(
                sorted({str(row.get("symbol") or "") for row in hit_rows if str(row.get("symbol") or "")})[
                    :MAX_SYMBOLS_PER_CANDIDATE
                ]
            )
            file_degree = sum(degrees.get(str(row.get("id") or ""), 0) for row in hit_rows)
            candidates.append(
                RankingCandidate(
                    canonical_id=path,
                    path=path,
                    symbols=symbols,
                    language=language_for_path(path),
                    content_excerpt=sources.excerpt(path),
                    centrality=min(1.0, file_degree / CENTRALITY_DEGREE_CAP),
                    relation_evidence=tuple(sorted({str(row.get("id") or "") for row in hit_rows})),
                )
            )
        return candidates

    def _symbol_degrees(self, *, hits_by_file: dict[str, list[dict[str, Any]]]) -> dict[str, int]:
        degrees: dict[str, int] = {}
        for rows in hits_by_file.values():
            for row in rows[:SYMBOLS_PER_FILE_FOR_EDGES]:
                node_id = str(row.get("id") or "")
                if not node_id:
                    continue
                degree = len(self._store.incoming_edges(node_id=node_id)) + len(
                    self._store.outgoing_edges(node_id=node_id)
                )
                degrees[node_id] = degree
        return degrees

    def _result_entry(self, ranked, *, hits_by_file, sources):
        candidate = ranked.candidate
        hit_rows = hits_by_file.get(candidate.path, [])
        snippets = []
        for row in hit_rows[:MAX_SNIPPETS_PER_RESULT]:
            provenance = dict(row.get("provenance") or {})
            snippet = sources.snippet(
                candidate.path,
                int(provenance.get("line_start") or 1),
                int(provenance.get("line_end") or provenance.get("line_start") or 1),
            )
            if snippet is not None:
                snippets.append(snippet)
        if not hit_rows:
            head = sources.snippet(candidate.path, 1, 20)
            if head:
                snippets.append(dict(head, kind="file_header"))
        return {
            "path": candidate.path,
            "source_sha256": sources.digests[candidate.path],
            "matched_ids": [row["id"] for row in hit_rows],
            "matched_signals": {
                item.signal: list(item.evidence)
                for item in ranked.contributions
                if item.evidence and item.normalized_value > 0
            },
            "score": ranked.score,
            "confidence": ranked.confidence,
            "file_role": ranked.file_role,
            "symbols": list(candidate.symbols),
            "snippets": snippets,
            "relations": self._relations_for(candidate.path, hit_rows=hit_rows),
        }

    def _relations_for(self, path: str, *, hit_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        relations: list[dict[str, Any]] = []
        seen: set[tuple[str, str, str, str]] = set()
        for row in hit_rows[:SYMBOLS_PER_FILE_FOR_EDGES]:
            node_id = str(row.get("id") or "")
            if not node_id:
                continue
            for edge in self._store.outgoing_edges(node_id=node_id)[:MAX_EDGES_PER_SYMBOL]:
                self._collect_relation(relations=relations, seen=seen, edge=edge)
            for edge in self._store.incoming_edges(node_id=node_id)[:MAX_EDGES_PER_SYMBOL]:
                self._collect_relation(relations=relations, seen=seen, edge=edge)
        return relations[:MAX_RELATIONS_PER_RESULT]

    @staticmethod
    def _collect_relation(
        *,
        relations: list[dict[str, Any]],
        seen: set[tuple[str, str, str, str]],
        edge: dict[str, Any],
    ) -> None:
        key = (
            str(edge.get("source_id") or ""),
            str(edge.get("target_id") or ""),
            str(edge.get("edge_type") or ""),
            str(edge.get("operation") or ""),
        )
        if key in seen:
            return
        seen.add(key)
        attributes = dict(edge.get("attributes") or {})
        if key[2] in {"bridge_calls", "http_calls"}:
            attributes["basis"] = edge.get("field")
        relations.append(
            {
                "edge_type": key[2],
                "source_id": key[0],
                "target_id": key[1],
                "confidence": edge.get("confidence"),
                "operation": edge.get("operation"),
                "evidence": {**attributes, **edge.get("metrics", {})},
                "heuristic": bool(attributes.get("heuristic") or edge.get("heuristic")),
            }
        )


def _query_terms(parsed: dict[str, list[str]]) -> list[str]:
    terms: list[str] = []
    for bucket in ("exact_symbol_terms", "phrase_terms", "broad_terms"):
        for term in parsed.get(bucket, []):
            normalized = str(term).strip()
            if normalized and normalized not in terms:
                terms.append(normalized)
    terms.sort(key=lambda term: (-len(term), term))
    return terms


def _clamp(value: int, *, lower: int, upper: int, default: int) -> int:
    try:
        numeric = int(value)
    except (TypeError, ValueError):
        return default
    return max(lower, min(upper, numeric))
