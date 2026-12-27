"""Hybrid symbol retrieval over multilingual concepts, references and local vectors."""

from __future__ import annotations

import math
import os
from collections import defaultdict
from pathlib import Path

from .concepts import analyze
from .embeddings import MODEL, MiniLM, describe
from .retrieval import CAMEL, STOP, WORD, words

NOISE = STOP | set(
    "lemma theorem proof def prop noncomputable have let then else true false simp using example".split()
)


def features(text):
    tags = analyze(text)
    weights = {w: 1.0 for w in words(text) - NOISE if len(w) >= 3 and w.isalpha()}
    for w in tags["terms"]:
        if len(w) >= 3 and w not in NOISE:
            weights.setdefault(w, 0.65)
    for c in tags["concepts"]:
        weights["#" + c] = 1.7
    return weights, tags


def explicit(question, lookup):
    parts = WORD.findall(question)
    return (
        (len(parts) == 1 and bool(lookup.names.get(parts[0].casefold())))
        or any("_" in token or "." in token or CAMEL.search(token) for token in parts)
        or question.strip().removeprefix("./") in lookup.paths
    )


class SemanticIndex:
    def __init__(self, lookup, graph):
        self.rows = lookup.rows
        self.has_lean = any(r.get("language") == "lean" for r in self.rows.values())
        self.postings = defaultdict(dict)
        self.tags = {}
        self.length = {}
        self.dense = None
        self.issue = None
        root = os.getenv("CODECOMPASS_MODEL_DIR")
        if root and root != "off" and self.rows:
            try:
                model = MiniLM(Path(root))
                model.index(self.rows)
                self.dense = model
            except (OSError, ValueError, RuntimeError) as exc:
                self.issue = "embedding_model_unavailable:" + type(exc).__name__
        names = {k: features(describe(r)) for k, r in self.rows.items()}
        neighbors = defaultdict(list)
        for e in graph.get("edges", ()):
            if e.get("edge_type") in {"references", "calls", "bridge_calls", "http_calls"}:
                links = neighbors[e["source_id"]]
                if len(links) < 24 and e["target_id"] in names:
                    links.append(e["target_id"])
        signatures = {n["id"]: n.get("content", "") for n in graph.get("nodes", ()) if n["id"] in names}
        for key, (primary, tags) in names.items():
            weights = primary.copy()
            self.tags[key] = tags
            for dest in neighbors[key]:
                for w, v in names[dest][0].items():
                    weights[w] = max(weights.get(w, 0), v * 0.48)
            for w, v in features(signatures.get(key, "")[:360])[0].items():
                weights[w] = max(weights.get(w, 0), v * 0.4)
            self.length[key] = 1 + 0.07 * len(primary) + 0.012 * len(weights)
            for w, v in weights.items():
                self.postings[w][key] = v

    def search(self, question):
        vec, tags = features(question)
        info = dict(**tags, model=MODEL if self.dense else None, warning=self.issue)
        if not (self.has_lean or self.dense or tags["concepts"]):
            return [], info
        scores = defaultdict(float)
        for w, q in sorted(vec.items()):
            posting = self.postings.get(w, {})
            idf = math.log1p(len(self.rows) / (1 + len(posting)))
            for key, weight in posting.items():
                scores[key] += idf * q * weight
        for key in scores:
            scores[key] /= self.length[key] ** 0.6
        dense = self.dense.scores(question) if self.dense else {}
        peak = max(scores.values(), default=0)
        if dense:
            # Combine independent signals. Keep weak, uncorroborated neighbors out.
            for k, similarity in dense.items():
                if k in scores or similarity >= 0.58:
                    scores[k] += max(3, peak * 0.38) * max(0, (similarity - 0.32) / 0.68)
        best = max(scores.values(), default=0)
        hits = []
        for k in sorted(scores, key=lambda k: (-scores[k], k))[:100]:
            if not best or scores[k] < 0.16 * best:
                break
            hits.append(dict(id=k, score=round(scores[k] / best, 6), cosine=dense.get(k), **self.tags[k]))
        return hits, info


def fuse(lookup, hits, signals, ranked, limit, weight):
    grouped = defaultdict(list)
    sem = {}
    for hit in ranked:
        row = lookup.rows[hit["id"]]
        path = row["file"]
        sem.setdefault(path, hit["score"])
        grouped[path].append(row)
    peak = max(signals.values(), default=1) or 1
    scores = {p: (1 - weight) * signals.get(p, 0) / peak + weight * sem.get(p, 0) for p in signals.keys() | sem.keys()}
    chosen = sorted(scores, key=lambda p: (-scores[p], p))[:limit]
    merged = {}
    for path in chosen:
        old = hits.get(path, [])
        new = grouped[path]
        order = new + old if weight > 0.5 else old + new
        merged[path] = list({r["id"]: r for r in order}.values())[:12]
    return merged, {p: scores[p] for p in chosen}
