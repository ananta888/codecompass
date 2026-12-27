"""Repository-local candidate lookup. Rank before truncating the candidate pool."""

from __future__ import annotations

import math
import re
from collections import defaultdict
from pathlib import PurePosixPath

STOP = set(
    """
a an are and as at by can does do did for from how i in into is it me of on show tell
the this code module to use was where which who with what why find explain defined implements function
auf aus bei bitte das den der die ein eine einer für gibt ich im in ist mit mir nach sind
und von was welche welcher welches wer wie wird werden wo zu zum zur zeig zeige erklärt
""".split()
)
WORD = re.compile(r"[\w']+(?:\.[\w']+)*")
CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")


def words(value):
    out = set()
    for token in WORD.findall(value):
        out.add(token.casefold())
        for part in CAMEL.sub(" ", token).replace("_", " ").replace(".", " ").split():
            if len(part) >= 3:
                out.add(part.casefold())
    return out


class Retrieval:
    """A lazily constructed dictionary of qualified names, components and file paths."""

    def __init__(self, payload):
        self.by_term = defaultdict(set)
        self.names = defaultdict(set)
        self.rows = {}
        self.paths = {}
        self.digests = {}
        self.by_path = defaultdict(set)
        self.stems = set()
        self.summaries = defaultdict(set)
        for node in payload.get("nodes", ()):
            if node.get("kind") != "file":
                if node.get("kind") in {"function", "class", "method", "local_function"}:
                    summary = str(node.get("content") or "")[:512]
                    if summary.startswith(("class ", "def ", "async def ")):
                        continue
                    for part in words(summary) - STOP:
                        self.summaries[part].add(node["id"])
                continue
            path = node["file"]
            self.stems.add(PurePosixPath(path).stem.casefold())
            self.paths[path] = words(path)
            self.digests[path] = (node.get("source_record") or {}).get("sha256")
            for term in self.paths[path]:
                self.by_path[term].add(path)
        for row in payload.get("semantic_nodes", ()):
            key = row["id"]
            self.rows[key] = row
            attr = row.get("attributes") or {}
            name = row.get("symbol", "")
            qualified = attr.get("qualified_name") or name
            module = attr.get("module")
            for alias in (name, qualified, (module + "." + qualified if module else qualified)):
                if alias:
                    self.names[alias.casefold()].add(key)
            for term in words(qualified):
                self.by_term[term].add(key)

    def lookup(self, question, limit):
        tokens = WORD.findall(question[:4096])[:64]
        raw = {t.casefold() for t in tokens}
        explicit = {t.casefold() for t in tokens if "_" in t or "." in t or CAMEL.search(t)}
        terms = words(" ".join(tokens)) - STOP
        if not terms:
            terms = raw & self.names.keys()
        # A misspelled explicit identifier must not silently match its fragments.
        exact = {k for t in raw for k in self.names.get(t, ())}
        strong = {k for t in explicit for k in self.names.get(t, ())}
        if explicit and not strong and not any(t in self.by_path or t in self.by_term for t in explicit):
            parts = words(" ".join(explicit)) - explicit - STOP
            if len(parts) < 2 or not all(p in self.by_term or p in self.by_path for p in parts):
                return {}, {}, []
        overlap = {term for term in terms if term in self.by_term or term in self.by_path}
        if not exact and not explicit and len(terms) >= 4 and len(overlap) < 2 and not raw & self.stems:
            return {}, {}, []
        weights = defaultdict(float)
        paths = defaultdict(float)
        for t in sorted(terms):
            ids = self.by_term.get(t, ())
            files = self.by_path.get(t, ())
            rarity = 1 + math.log1p(len(self.rows) / (1 + len(ids) + len(files)))
            for key in ids:
                weights[key] += rarity
            for path in files:
                paths[path] += rarity * 0.6
        # Recover joined identifiers such as writebuffer from spaced vocabulary.
        # Require a full segmentation into two independently requested parts.
        if not strong and 1 < len(terms) <= 24:
            parts = {part for part in terms if len(part) >= 4 and part.isalpha()}
            stems = {p[:-3] + "y" if p.endswith("ied") else p for p in parts}
            for first in sorted(stems):
                for last in sorted(stems - {first}):
                    for key in self.by_term.get(first + last, ()):
                        weights[key] += 12
            for key in list(weights):
                support = sum(key in self.summaries.get(t, ()) for t in terms)
                if support >= 2:
                    weights[key] += 2 * support
        for key in exact:
            weights[key] += 100 if key in strong or len(raw) == 1 else 2
        # Keep a partial-name lookup for an isolated prefix, never for stopwords.
        if not weights and not paths and len(raw) == 1 and terms and not explicit:
            token = next(iter(raw))
            if len(token) >= 3:
                for name, ids in self.names.items():
                    if token in name:
                        for key in ids:
                            weights[key] = max(weights[key], len(token) / len(name))
        hits = defaultdict(list)
        for key in sorted(weights, key=lambda k: (-weights[k], k)):
            row = self.rows[key]
            hits[row["file"]].append(row)
        scores = {}
        for path in paths.keys() | hits.keys():
            top = hits.get(path, [])
            stem = PurePosixPath(path).name.casefold()
            path_terms = self.paths[path] & terms
            signals = {t for t in terms if any(row["id"] in self.by_term.get(t, ()) for row in top[:5])}
            coverage = len(path_terms | signals)
            scores[path] = (
                (weights[top[0]["id"]] if top else 0) + paths[path] + 4 * coverage + (150 if stem in raw else 0)
            )
        exact_path = question.strip().removeprefix("./").casefold()
        for path in scores:
            if path.casefold() == exact_path:
                scores[path] += 300
        chosen = sorted(scores, key=lambda p: (-scores[p], p))[:limit]
        ambiguous = sorted(t for t in raw if len(self.names.get(t, ())) > 1 and (t in explicit or not strong))
        return {p: hits[p][:12] for p in chosen}, {p: scores[p] for p in chosen}, ambiguous[:12]


def expand(question):
    aliases = {
        "datei": "file",
        "dateien": "files",
        "pfad": "path",
        "pfads": "path",
        "pfade": "paths",
        "fehler": "error",
        "aufrufer": "caller",
        "aufrufe": "calls",
        "abhängigkeiten": "dependencies",
        "klasse": "class",
        "schnittstelle": "interface",
        "suche": "search",
        "dienst": "service",
        "methode": "method",
        "tests": "tests",
        "rolle": "role",
        "rollen": "roles",
        "kennzahlen": "metrics evaluation",
        "bewertung": "evaluation",
        "kanten": "edges",
        "knoten": "node",
        "gewichtung": "weights",
        "architektur": "architecture",
        "zentralität": "centrality",
    }
    parts = WORD.findall(question)
    translations = sorted({aliases[t.casefold()] for t in parts if t.casefold() in aliases})
    return " ".join([question, *translations])
