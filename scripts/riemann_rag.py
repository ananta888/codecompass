"""Offline Riemann simplification challenge. Run from a CodeCompass checkout."""
import argparse
import json
import math
import re
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ananta_codecompass.graph_store import CodeCompassGraphStore
from codecompass_slice.indexer import RepositoryIndexer
from codecompass_slice.lean_evidence import evidence
from codecompass_slice.manifest import scan_repository

REV = "72fead102f663d5c7a407964a13dc0cf9d977207"
MANIFEST = "df29f1a6f8f7f5276dcd931720b539b57e6fcfd4e890c58d6021189efcbb0f1c"
K = 5
# Targets identify evidence for the requested step, not every dependency.
CASES = [
    ("Explain why riemannZeta_eq_zero_re needs no second proof.",
     ["riemannZeta_eq_zero_re", "riemannHypothesis", "RiemannZetaZerosOnLine"]),
    ("Simplify riemannHypothesis into a right half-plane argument and reflection.",
     ["riemannHypothesis", "New.grh", "New.zeta_zeros_on_line"]),
    ("Explain New.grh using the prime error bound and analytic criterion.",
     ["New.grh", "eventually_primeError_le_rpow", "entireL_ne_zero_of_primeError_le"]),
    ("Reduce eventually_primeError_le_rpow to the choice of data, window and main inequality.",
     ["eventually_primeError_le_rpow", "exists_data", "IsPolar.exists_window_sub_mul_le",
      "star_inequality"]),
    ("Explain the two geometric inputs before cancelling the common height in star_inequality.",
     ["star_inequality", "Data.integral_forms_long", "Data.exists_family_covolumeSq_le"]),
    ("Explain the twist and Landau steps in entireL_ne_zero_of_primeError_le.",
     ["entireL_ne_zero_of_primeError_le", "exists_entireL_quadTwist_ne_zero", "IsPolar.landau"]),
    ("Reduce New.zeros_on_line to reflection and the nonvanishing hypothesis.",
     ["New.zeros_on_line", "LFunction_one_sub_eq_zero", "DirichletLNonvanishingRightOfHalf"]),
    ("Explain LFunction_eq_zero_re_of_isPrimitive via the general theorem and its proof.",
     ["LFunction_eq_zero_re_of_isPrimitive", "LFunction_eq_zero_re", "New.zeros_on_line", "New.grh"]),
]


EXTRA = [
    ("How does LFunction_one_sub_eq_zero reduce to primitive characters and Euler factors?",
     ["LFunction_one_sub_eq_zero", "exists_isPrimitive_changeLevel_eq", "prod_euler_factor_ne_zero"]),
    ("Expand primeError_eq_sum using the definitions of the weighted sum and error.",
     ["primeError_eq_sum","primeError","lambdaSum","lambdaClass"]),
    ("Explain the weights and logarithmic term of primeError.",
     ["primeError","lambdaSum","logDerivMean","lambdaClass"]),
    ("Explain abs_lambdaSum_exp_le via the bound on each term.",
     ["abs_lambdaSum_exp_le","lambdaSum","lambdaClass_nonneg_and_abs_le"]),
]


def tokens(text):
    return re.findall(r"[\w']+", text.casefold())


def passages(root, graph):
    files = defaultdict(list)
    for node in graph["nodes"]:
        if node["id"].startswith("lean:"):
            line = int(node["id"].rsplit("::", 1)[0].rsplit(":", 1)[1])
            files[node["file"]].append((line, node["id"]))
    out = {}
    for path, starts in files.items():
        lines = (root / path).read_text(encoding="utf-8").splitlines()
        starts.sort()
        for i, (start, key) in enumerate(starts):
            stop = starts[i + 1][0] - 1 if i + 1 < len(starts) else len(lines)
            out[key] = "\n".join(lines[start - 1:min(stop, start + 39)])[:2000]
    return out


class Retrieval:
    def __init__(self, chunks, store):
        self.store = store
        self.length = {}
        self.postings = defaultdict(dict)
        for key, text in chunks.items():
            terms = tokens(text)
            self.length[key] = len(terms)
            for term, freq in Counter(terms).items():
                self.postings[term][key] = freq
        self.avg = sum(self.length.values()) / len(chunks)

    def rank(self, question):
        scores = Counter()
        for term in sorted(set(tokens(question))):
            docs = self.postings.get(term, {})
            idf = math.log((len(self.length) + 1) / (len(docs) + 0.5))
            for key, tf in docs.items():
                scores[key] += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * self.length[key] / self.avg))
        # Both methods get identical exact symbol lookup for named questions.
        words = set(re.findall(r"[\w.']+", question.rstrip(".")))
        boost = 1 + max(scores.values(), default=0)
        for key in self.length:
            if key.split("::")[-1] in words:
                scores[key] += boost
        if not scores:
            return [], []
        lexical = sorted(scores, key=lambda x: (-scores[x], x))
        # Keep the best lexical passage. Expand references without consulting targets.
        seed = lexical[0]
        depth = {seed: 0}
        frontier = [seed]
        for distance in (1, 2):
            following = []
            for key in frontier:
                for edge in self.store.outgoing_edges(node_id=key, allowed_edge_types={"references"}):
                    dest = edge["target_id"]
                    if dest not in depth and dest in self.length:
                        depth[dest] = distance
                        following.append(dest)
            frontier = following
        def priority(key):
            bonus = 0
            if key in depth:
                kind = self.store.get_node(node_id=key)["kind"]
                bonus = (1 if kind in {"lemma", "theorem"} else 0.5) / depth[key]
            return -(scores[key] / scores[seed] + bonus), depth.get(key, 3), key
        candidates = (set(lexical) | set(depth)) - {seed}
        return lexical[:K], [seed] + sorted(candidates, key=priority)[:K - 1]


def evaluate(root, index, cases=CASES):
    if scan_repository(root).manifest_hash != MANIFEST:
        raise SystemExit(f"Expected clean grh-compact/src at lsernau/grh-lean@{REV}")
    result = RepositoryIndexer(repo_root=root, index_path=index).index()
    store = CodeCompassGraphStore(index_path=index)
    graph = store.load()
    chunks = passages(root, graph)
    engine = Retrieval(chunks, store)
    ids = defaultdict(list)
    for key in chunks:
        ids[key.split("::")[-1]].append(key)
    report = {"revision": REV, "manifest": result.manifest_hash, "k": K,
              "passages": len(chunks), "cases": [], "metrics": {}}
    for prompt, names in cases:
        baseline, expanded = engine.rank(prompt)
        if any(len(ids[name]) != 1 for name in names):
            raise ValueError(f"Missing or ambiguous target in {names}")
        gold = [ids[name][0] for name in names]
        row = {"question": prompt, "targets": gold}
        ranked = [row["id"] for row in evidence(root, store, prompt, K)]
        for method, keys in [("bm25", baseline), ("graph", expanded), ("evidence", ranked)]:
            missing = sorted(set(gold) - set(keys))
            row[method] = {"recall": 1 - len(missing) / len(gold), "missing": missing,
                           "context": [{"id": key, "text": chunks[key]} for key in keys]}
        report["cases"].append(row)
    for method in ("bm25", "graph", "evidence"):
        values = [row[method]["recall"] for row in report["cases"]]
        report["metrics"][method] = {"macro_recall": sum(values) / len(values),
                                      "complete_cases": values.count(1)}
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("src", type=Path, help="Pinned grh-compact/src directory")
    parser.add_argument("--blind", choices=["bm25", "graph", "evidence"], help="Emit only questions and retrieved evidence")
    parser.add_argument("--extra",action="store_true",help="Run four separate transfer questions")
    parser.add_argument("--check", action="store_true", help="Fail unless graph recall improves")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        report = evaluate(args.src, Path(tmp) / "index.json", EXTRA if args.extra else CASES)
    output = report
    if args.blind:
        output = [{"question": row["question"], "context": row[args.blind]["context"]}
                  for row in report["cases"]]
    print(json.dumps(output, ensure_ascii=False, indent=2))
    metrics = report["metrics"]
    if args.check and metrics["evidence"]["macro_recall"] <= metrics["bm25"]["macro_recall"]:
        raise SystemExit("Graph expansion did not improve macro recall")
