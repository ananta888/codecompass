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

from .evidence import extract_snippet, read_excerpt
from .lean_evidence import evidence
from .manifest import language_for_path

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
        self._store = CodeCompassGraphStore(index_path=index_path)
        self._ranker = ranker or UniversalSourceRanker()

    @property
    def manifest_hash(self) -> str:
        state = dict(self._store.load().get("state") or {})
        return str(state.get("manifest_hash") or "")

    def query(self, question: str, *, limit: int = DEFAULT_QUERY_LIMIT) -> dict[str, Any]:
        """Rank repository files for a question and attach bounded evidence."""
        normalized = str(question or "").strip()
        bounded_limit = _clamp(int(limit), lower=1, upper=MAX_QUERY_LIMIT, default=DEFAULT_QUERY_LIMIT)
        if not normalized:
            return self._empty_envelope(limit=bounded_limit, warnings=["empty_query"])

        parsed = parse_codecompass_query(normalized)
        terms = _query_terms(parsed)
        hits_by_file = self._symbol_hits_by_file(terms=terms)
        candidates = self._build_candidates(terms=terms, hits_by_file=hits_by_file)

        ranking = self._ranker.rank(
            RankingInput(
                query=normalized,
                candidates=candidates,
                repository_revision=self.manifest_hash,
                index_digest=self.manifest_hash,
            ),
            top_k=bounded_limit,
        )
        results = [self._result_entry(ranked, hits_by_file=hits_by_file) for ranked in ranking.ranked]
        return {
            "schema": QUERY_RESULT_SCHEMA,
            "question": normalized,
            "manifest_hash": self.manifest_hash,
            "ranking_version": ranking.ranking_version,
            "profile_id": ranking.profile_id,
            "repository_revision": ranking.repository_revision,
            "results": results,
            "lean_evidence": evidence(self._repo_root,self._store,normalized,bounded_limit),
            "warnings": [],
            "diagnostics": {
                "bounded": True,
                "limit": bounded_limit,
                "query_terms": len(terms),
                "candidate_files": len(candidates),
                "symbol_hits": sum(len(nodes) for nodes in hits_by_file.values()),
            },
        }

    def node(self, node_id: str) -> dict[str, Any]:
        """Return one graph node with its bounded incident edges."""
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
        collected_edges: dict[tuple[str, str, str], dict[str, Any]] = {}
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

    def architecture(self, query_type: str, seed: str, *, field: str | None = None, depth: int | None = None) -> dict[str, Any]:
        """Run a whitelisted kernel architecture query with an FTS seed fallback."""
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

    def _symbol_hits_by_file(self, terms: list[str]) -> dict[str, list[dict[str, Any]]]:
        hits_by_file: dict[str, list[dict[str, Any]]] = {}
        seen_ids: set[str] = set()
        for term in terms[:MAX_QUERY_TERMS]:
            for row in self._store.find_semantic_nodes(symbol=term, limit=MAX_SEED_SYMBOLS_PER_TERM):
                node_id = str(row.get("id") or "")
                if not node_id or node_id in seen_ids:
                    continue
                seen_ids.add(node_id)
                file = str(row.get("file") or "")
                if file:
                    hits_by_file.setdefault(file, []).append(row)
        for file in hits_by_file:
            hits_by_file[file].sort(key=lambda row: (int(row.get("provenance", {}).get("line_start") or 0), str(row.get("id"))))
        return {file: hits_by_file[file] for file in sorted(hits_by_file)}

    def _build_candidates(
        self,
        *,
        terms: list[str],
        hits_by_file: dict[str, list[dict[str, Any]]],
    ) -> list[RankingCandidate]:
        lexical_files = self._lexical_path_files(terms=terms)
        candidate_paths = sorted(set(hits_by_file) | lexical_files)[:MAX_CANDIDATE_FILES]
        degrees = self._symbol_degrees(hits_by_file=hits_by_file)
        candidates: list[RankingCandidate] = []
        for path in candidate_paths:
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
                    language=language_for_path(path) if path.endswith((".py", ".lean")) else "unknown",
                    content_excerpt=read_excerpt(self._repo_root, path),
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

    def _lexical_path_files(self, terms: list[str]) -> set[str]:
        payload = self._store.load()
        node_index = dict(payload.get("node_index") or {})
        by_kind = dict(node_index.get("by_kind") or {})
        by_id = dict(node_index.get("by_id") or {})
        matches: set[str] = set()
        lowered_terms = [term.lower() for term in terms if len(term) >= MIN_LEXICAL_TOKEN_LEN]
        for node_id in by_kind.get(FILE_NODES_KIND, []):
            node = by_id.get(node_id)
            if not isinstance(node, dict):
                continue
            path = str(node.get("file") or node.get("name") or "")
            path_lower = path.lower()
            if any(term in path_lower for term in lowered_terms):
                matches.add(path)
        return matches

    def _result_entry(self, ranked: RankedCandidate, *, hits_by_file: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
        candidate = ranked.candidate
        hit_rows = hits_by_file.get(candidate.path, [])
        snippets = []
        for row in hit_rows[:MAX_SNIPPETS_PER_RESULT]:
            provenance = dict(row.get("provenance") or {})
            snippet = extract_snippet(
                self._repo_root,
                candidate.path,
                int(provenance.get("line_start") or 1),
                int(provenance.get("line_end") or provenance.get("line_start") or 1),
            )
            if snippet is not None:
                snippets.append(snippet)
        return {
            "path": candidate.path,
            "score": ranked.score,
            "confidence": ranked.confidence,
            "file_role": ranked.file_role,
            "symbols": list(candidate.symbols),
            "snippets": snippets,
            "relations": self._relations_for(candidate.path, hit_rows=hit_rows),
        }

    def _relations_for(self, path: str, *, hit_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        relations: list[dict[str, Any]] = []
        seen: set[tuple[str, str, str]] = set()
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
        seen: set[tuple[str, str, str]],
        edge: dict[str, Any],
    ) -> None:
        key = (
            str(edge.get("source_id") or ""),
            str(edge.get("target_id") or ""),
            str(edge.get("edge_type") or ""),
        )
        if key in seen:
            return
        seen.add(key)
        attributes = dict(edge.get("attributes") or {})
        relations.append(
            {
                "edge_type": key[2],
                "source_id": key[0],
                "target_id": key[1],
                "confidence": edge.get("confidence"),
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
