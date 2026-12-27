"""Bounded evidence for named Lean declarations. Uses no benchmark labels."""

import re
from collections import defaultdict

from .evidence import extract_snippet


def _words(text):
    return {
        word.lower() for word in re.findall(r"[^\W_]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", text)) if len(word) >= 3
    }


def evidence(root, store, question, limit=5, *, sources=None):
    """Expand a unique explicit seed. Preserve per-symbol snippets and provenance."""
    if not store.load().get("semantic_index", {}).get("by_language", {}).get("lean"):
        return []
    seeds = []
    for token in dict.fromkeys(re.findall(r"[\w']+(?:\.[\w']+)*", question)[:32]):
        if len(token) < 3:
            continue
        hits = [n for n in store.find_nodes_by_name(name=token) if n["id"].startswith("lean:") and n["name"] == token]
        if len(hits) == 1:
            seeds.append(hits[0]["id"])
    if not seeds:
        return []
    seed = max(seeds, key=lambda k: len(k.split("::")[-1]))
    points = defaultdict(list)
    meta = {}
    for n in store.load()["semantic_nodes"]:
        if n.get("language") == "lean":
            line = n["provenance"]["line_start"]
            points[n["file"]].append(line)
            meta[n["id"]] = (n["file"], line, n["symbol"], n["semantic_kind"])
    snippets = {}

    def passage(key):
        if key not in snippets:
            file, start, _, _ = meta[key]
            end = min([start + 39] + [n - 1 for n in points[file] if n > start])
            snippet = sources.snippet(file, start, end) if sources else extract_snippet(root, file, start, end)
            snippets[key] = snippet["text"][:2000] if snippet else ""
        return snippets[key]

    query = _words(question) - _words(meta[seed][2])
    parents = {seed: None}
    ranks = {seed: 10.0}
    queue = [seed]
    for depth in (1, 2):
        following = []
        for parent in queue[:20]:
            body = passage(parent).split(":=", 1)[-1]
            for edge in store.outgoing_edges(node_id=parent, allowed_edge_types={"references"})[:80]:
                key = edge["target_id"]
                if key not in meta or key in parents:
                    continue
                _, _, name, kind = meta[key]
                pos = body.find(name.split(".")[-1])
                early = 0 if pos < 0 else 0.25 / (1 + pos / 300)
                overlap = len(query & _words(name))
                weight = 1 if kind in {"theorem", "lemma"} else 0.65
                uses = len(store.incoming_edges(node_id=key, allowed_edge_types={"references"}))
                ranks[key] = (weight + early + 0.35 * min(2, overlap) + 1.4 / max(1, uses)) / (depth**2)
                parents[key] = parent
                following.append(key)
        queue = sorted(following, key=lambda key: (-ranks[key], key))
    return [
        {"id": key, "via": parents[key], "heuristic": key != seed, "text": passage(key)}
        for key in sorted(ranks, key=lambda k: (-ranks[k], k))[: max(1, min(10, limit))]
        if passage(key) and (parents[key] is None or passage(parents[key]))
    ]
