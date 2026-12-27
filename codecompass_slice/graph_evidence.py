"""Bounded Lean evidence for semantic queries with no unique declaration match."""

from bisect import bisect_right
from collections import defaultdict
from itertools import islice
from math import isfinite

from .evidence import QuerySources

MAX_HITS = 20
MAX_SEEDS = 4
MAX_EDGES = 48
MAX_PASSAGES = 32
MAX_CHARS = 2000


def _labels(values):
    return sorted({v for v in values if isinstance(v, str) and v})[:16]


def expand_evidence(root, store, hits, limit=5, *, sources=None):
    """Expand ordered semantic matches through verified, lexical Lean references.

    Every result is heuristic, including direct semantic matches. The existing
    named-symbol search is separate and retains its exact-seed semantics.
    """
    budget = min(10, int(limit))
    hits = list(islice(hits or (), MAX_HITS))
    if not hits or budget <= 0:
        return []
    payload = store.load()
    digests = {node["file"]: (node.get("source_record") or {}).get("sha256")
               for node in payload.get("nodes", ()) if node.get("kind") == "file"}
    if sources is None:
        sources = QuerySources(root, digests)
    meta = {}
    points = defaultdict(list)
    for node in payload.get("semantic_nodes", ()):
        if node.get("language") != "lean":
            continue
        start = (node.get("provenance") or {}).get("line_start")
        if not isinstance(start, int) or start < 1:
            continue
        path = node["file"]
        meta[node["id"]] = path, start
        points[path].append(start)
    for lines in points.values():
        lines.sort()

    passages = {}

    def passage(key):
        if key in passages:
            return passages[key]
        if len(passages) >= MAX_PASSAGES:
            return None
        file, start = meta[key]
        lines = points[file]
        pos = bisect_right(lines, start)
        stop = lines[pos]-1 if pos < len(lines) else start+39
        snippet = sources.snippet(file, start, min(start+39, stop))
        if not snippet or not snippet.get("sha256") or snippet["sha256"] != digests.get(file):
            passages[key] = None
            return None
        text = snippet["text"][:MAX_CHARS]
        passages[key] = {
            "id": key, "file": file, "text": text, "heuristic": True,
            "line_start": start, "line_end": start+text.count("\n"), "sha256": snippet["sha256"],
            "truncated": snippet["truncated"] or stop > start+39 or len(snippet["text"]) > MAX_CHARS,
        }
        return passages[key]

    ordered = {}
    for hit in hits:
        key = hit.get("id")
        score = hit.get("score")
        if key in ordered or key not in meta or not isinstance(score, (float, int)) or not isfinite(score):
            continue
        ordered[key] = hit
    selected = {}
    frontier = []
    seed_limit = min(MAX_SEEDS, (budget+1)//2)

    def add_seed(key):
        if key in selected or not (row := passage(key)):
            return
        hit = ordered[key]
        selected[key] = dict(row, via=None, reason="semantic_seed", seed_ids=[key], depth=0,
                             score=hit["score"], domains=_labels(hit.get("domains", [])),
                             concepts=_labels(hit.get("concepts", [])))
        frontier.append(key)

    for key in ordered:
        add_seed(key)
        if len(frontier) == seed_limit:
            break

    for depth in (1, 2):
        if not frontier or len(selected) >= budget:
            break
        links = defaultdict(list)
        for parent in frontier:
            for reason, direction, endpoint in (
                ("reference", store.outgoing_edges, "target_id"),
                ("referenced_by", store.incoming_edges, "source_id"),
            ):
                # A reverse step is useful for consumers of a lemma. Do not
                # continue to arbitrary siblings through reverse steps.
                if depth == 2 and (reason != "reference" or selected[parent]["reason"] == "referenced_by"):
                    continue
                edges = direction(node_id=parent, allowed_edge_types={"references"})
                for edge in islice(edges, MAX_EDGES):
                    key = edge[endpoint]
                    if key in meta and key not in selected:
                        links[key].append((parent, reason))

        def priority(key):
            entries = links[key]
            seeds = {s for parent, _ in entries for s in selected[parent]["seed_ids"]}
            forward = any(reason == "reference" for _, reason in entries)
            return (-len(seeds), not forward, key not in ordered, -ordered.get(key, {}).get("score", 0), key)

        following = []
        for key in sorted(links, key=priority):
            if len(selected) == budget or len(passages) >= MAX_PASSAGES:
                break
            snippet = passage(key)
            if not snippet:
                continue
            entries = links[key]
            parents = [parent for parent, _ in entries]
            seed_ids = sorted({s for parent in parents for s in selected[parent]["seed_ids"]})
            via, reason = min(entries, key=lambda pair: pair[1] != "reference")
            if len(seed_ids) > 1 and all(r == "reference" for _, r in entries):
                reason = "shared_reference"
            hit = ordered.get(key, {})
            selected[key] = dict(snippet, via=via, reason=reason, seed_ids=seed_ids, depth=depth,
                                 score=hit.get("score"), domains=_labels(hit.get("domains", [])),
                                 concepts=_labels(hit.get("concepts", [])))
            following.append(key)
        frontier = following

    # Disconnected semantic hits remain useful when the graph is sparse.
    for key in ordered:
        if len(selected) >= budget:
            break
        add_seed(key)
    return list(selected.values())
