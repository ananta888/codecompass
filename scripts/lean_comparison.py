"""Offline cross-checkout comparison on the pinned grh-compact corpus."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import sys
import tempfile
from collections import defaultdict
from pathlib import Path
from statistics import mean

REV = "72fead102f663d5c7a407964a13dc0cf9d977207"
MANIFEST = "df29f1a6f8f7f5276dcd931720b539b57e6fcfd4e890c58d6021189efcbb0f1c"
BLIND = [
    ("blind_de", "Wie groß ist die Gaußsumme eines primitiven Charakters im Betrag?", "norm_gaussSum_of_isPrimitive"),
    (
        "blind_de",
        "Wie ergibt sich der Wert einer quadratischen Verdrehung an einer ganzen Zahl über das Legendre-Symbol?",
        "quadTwist_apply",
    ),
    ("blind_de", "Welche Formel wertet das Laplace-Integral einer Potenz mithilfe einer Fakultät aus?", "laplace_pow"),
    (
        "blind_de",
        "Wo wird aus einer Kongruenz zu eins die Teilerfremdheit zum Modul gefolgert?",
        "Nat.ModEq.coprime_of_modEq_one",
    ),
    ("blind_de", "Warum bleibt eine automorphe Funktion bei komplexer Konjugation automorph?", "IsAutomorphic.conj"),
    (
        "blind_de",
        "Welche Abschätzung vergleicht das erste Minimum mit der Norm eines von null verschiedenen Gittervektors?",
        "firstMinimum_le",
    ),
    (
        "blind_en",
        "Which Pólya–Vinogradov estimate bounds partial character sums up to an integer cutoff?",
        "polya_vinogradov",
    ),
    (
        "blind_en",
        "Where is the Mellin transform of a Gaussian monomial expressed using the real gamma factor?",
        "gaussianMellin_eq",
    ),
    (
        "blind_en",
        "How is the product of a character value with the Möbius function bounded in norm?",
        "norm_mul_moebius_le_one",
    ),
    ("blind_en", "Which integral over the quotient measure defines the Petersson pairing?", "petersson"),
    (
        "blind_en",
        "Where is square integrability of an automorphic form with respect to the quotient measure established?",
        "IsForm.memLp",
    ),
    (
        "blind_en",
        "Where is an integer multiple of a vector shown to lie in the base lattice?",
        "exists_smul_mem_baseLattice",
    ),
]
DEUTSCH = [
    "Warum braucht die Aussage, dass jede nichttriviale Nullstelle der Zetafunktion "
    "den Realteil ein halb hat, keinen eigenen Beweis?",
    "Wie folgt die Riemannsche Vermutung aus der Nullstellenfreiheit in der rechten Halbebene und der Spiegelung?",
    "Wie folgt aus der Fehlerschranke für Primzahlen die Nullstellenfreiheit der Dirichlet-L-Funktionen?",
    "Welche Daten, welches Fenster und welche Hauptungleichung ergeben die Potenzschranke für den Primzahlfehler?",
    "Welche Abschätzungen für ganzzahlige Formen und Kovolumen werden vor dem Kürzen der gemeinsamen Höhe verwendet?",
    "Wo werden die quadratische Verdrehung und das Argument von Landau verwendet, um Nullstellen auszuschließen?",
    "Wie folgt aus der Spiegelung und der Nullstellenfreiheit rechts der kritischen Geraden "
    "die Aussage für Dirichlet-Charaktere?",
    "Wie folgt der Nullstellensatz für primitive Charaktere aus dem allgemeinen Satz?",
    "Wie reduziert man die Spiegelung einer L-Funktion auf primitive Charaktere "
    "und nicht verschwindende Eulerfaktoren?",
    "Wie schreibt man den Primzahlfehler als gewichtete Summe über Restklassen?",
    "Welche gewichtete Summe und welche logarithmische Ableitung definieren den Primzahlfehler?",
    "Wie wird der Betrag der exponentiellen Lambda-Summe gliedweise abgeschätzt?",
]
QUESTIONS = [
    "Why is the real part of each nontrivial zeta zero one half, without proving a second theorem?",
    "How is the Riemann hypothesis derived from nonvanishing in the right half plane and reflection?",
    "How does a prime error bound imply nonvanishing of Dirichlet L functions?",
    "Which data, window estimate and main inequality give the eventual power bound for the prime error?",
    "Which integral forms and covolume estimates are used before cancelling the common height in the star inequality?",
    "Where are the quadratic twist and Landau argument used to exclude zeros from the prime error estimate?",
    "How does reflection turn right half plane nonvanishing into the critical line statement for Dirichlet characters?",
    "How does the zero theorem for primitive characters follow from the general Dirichlet character result?",
    "How does reflection of an L function reduce to primitive characters and nonzero Euler factors?",
    "How do you expand the prime error as a weighted sum over residue classes?",
    "Which weighted sum and logarithmic derivative define the error in the prime number estimate?",
    "How is the absolute value of the exponential lambda sum bounded term by term?",
]
CASES = [
    (
        "Explain why riemannZeta_eq_zero_re needs no second proof.",
        ["riemannZeta_eq_zero_re", "riemannHypothesis", "RiemannZetaZerosOnLine"],
    ),
    (
        "Simplify riemannHypothesis into a right half-plane argument and reflection.",
        ["riemannHypothesis", "New.grh", "New.zeta_zeros_on_line"],
    ),
    (
        "Explain New.grh using the prime error bound and analytic criterion.",
        ["New.grh", "eventually_primeError_le_rpow", "entireL_ne_zero_of_primeError_le"],
    ),
    (
        "Reduce eventually_primeError_le_rpow to the choice of data, window and main inequality.",
        ["eventually_primeError_le_rpow", "exists_data", "IsPolar.exists_window_sub_mul_le", "star_inequality"],
    ),
    (
        "Explain the two geometric inputs before cancelling the common height in star_inequality.",
        ["star_inequality", "Data.integral_forms_long", "Data.exists_family_covolumeSq_le"],
    ),
    (
        "Explain the twist and Landau steps in entireL_ne_zero_of_primeError_le.",
        ["entireL_ne_zero_of_primeError_le", "exists_entireL_quadTwist_ne_zero", "IsPolar.landau"],
    ),
    (
        "Reduce New.zeros_on_line to reflection and the nonvanishing hypothesis.",
        ["New.zeros_on_line", "LFunction_one_sub_eq_zero", "DirichletLNonvanishingRightOfHalf"],
    ),
    (
        "Explain LFunction_eq_zero_re_of_isPrimitive via the general theorem and its proof.",
        ["LFunction_eq_zero_re_of_isPrimitive", "LFunction_eq_zero_re", "New.zeros_on_line", "New.grh"],
    ),
]
EXTRA = [
    (
        "How does LFunction_one_sub_eq_zero reduce to primitive characters and Euler factors?",
        ["LFunction_one_sub_eq_zero", "exists_isPrimitive_changeLevel_eq", "prod_euler_factor_ne_zero"],
    ),
    (
        "Expand primeError_eq_sum using the definitions of the weighted sum and error.",
        ["primeError_eq_sum", "primeError", "lambdaSum", "lambdaClass"],
    ),
    (
        "Explain the weights and logarithmic term of primeError.",
        ["primeError", "lambdaSum", "logDerivMean", "lambdaClass"],
    ),
    (
        "Explain abs_lambdaSum_exp_le via the bound on each term.",
        ["abs_lambdaSum_exp_le", "lambdaSum", "lambdaClass_nonneg_and_abs_le"],
    ),
]


def digest(obj):
    return hashlib.sha256(
        json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def prompts(keys):
    ids = defaultdict(list)
    for key in keys:
        ids[key.split("::")[-1]].append(key)

    def case(kind, question, names):
        if any(len(ids[name]) != 1 for name in names):
            raise ValueError(f"Missing or ambiguous target: {names}")
        return {"kind": kind, "q": question, "gold": [ids[name][0] for name in names]}

    combined = CASES + EXTRA
    rows = [case("main" if i < 8 else "extra", q, names) for i, (q, names) in enumerate(combined)]
    for kind, questions in (("de", DEUTSCH), ("natural", QUESTIONS)):
        rows.extend(case(kind, q, names) for q, (_, names) in zip(questions, combined, strict=True))
    pool = [n for n in ids if len(ids[n]) == 1 and len(n) > 12 and "_" in n and re.fullmatch("[a-zA-Z0-9_]+", n)]
    for name in sorted(pool, key=lambda n: hashlib.sha256(n.encode()).digest())[:100]:
        rows.append(case("exact", name, [name]))
        split = re.sub(r"([a-z])([A-Z])", r"\1 \2", name.replace("_", " ")).lower()
        rows.append(case("split", split, [name]))
    if digest(rows) != "8fd97caeb53b5845cbe0cddfdda8b4135dc2b3ced0a88657d10c0d7d92053912":
        raise ValueError("Original 236 queries or their declaration IDs have changed")
    original = {key for row in rows for key in row["gold"]}
    for kind, q, name in BLIND:
        row = case(kind, q, [name])
        if original.intersection(row["gold"]):
            raise ValueError("Held-out target overlaps the original benchmark")
        rows.append(row)
    if len(rows) != 248:
        raise ValueError("Incomplete question suite")
    return rows


def position(key):
    path, line = key[5:].split("::")[0].rsplit(":", 1)
    return path, int(line)


def coverage(row):
    gold = row["gold"]
    files = list(dict.fromkeys(position(key)[0] for key in gold))
    snippets = [
        key
        for key in gold
        if any(path == position(key)[0] and start <= position(key)[1] <= end for path, start, end in row["snips"])
    ]

    def recall(expected, actual):
        return len(set(expected).intersection(actual)) / len(expected)

    return dict(
        lean=recall(gold, row["lean"]),
        first=files[0] in row["files"][:1],
        hit5=files[0] in row["files"],
        files=recall(files, row["files"]),
        snips=recall(gold, snippets),
        seed_snip=gold[0] in snippets,
        lean3=recall(gold, row["lean"][:3]),
    )


def summaries(rows):
    groups = defaultdict(list)
    for row in rows:
        kind = row["kind"]
        groups[kind].append(coverage(row))
        if kind in ("main", "extra"):
            groups["known"].append(coverage(row))
        if kind.startswith("blind_"):
            groups["blind"].append(coverage(row))
    return {
        name: {"n": len(items), **{k: round(mean(item[k] for item in items) * 100, 2) for k in items[0]}}
        for name, items in groups.items()
    }


def compare(current, baseline):
    if any(current[k] != baseline[k] for k in ("manifest", "k", "suite_sha256")):
        raise ValueError("Incompatible corpus, depth or question suite")
    equal = defaultdict(int)
    for old, new in zip(baseline["rows"], current["rows"], strict=True):
        if any(old[key] != new[key] for key in ("kind", "q", "gold")):
            raise ValueError("Unpaired query")
        equal[new["kind"]] += int(old["lean"] == new["lean"] and old["texts"] == new["texts"])
    before, after = summaries(baseline["rows"]), summaries(current["rows"])
    return {
        "unchanged_lean_by_kind": dict(equal),
        "baseline": before,
        "delta_pp": {
            group: {metric: round(value - before[group][metric], 2) for metric, value in stats.items() if metric != "n"}
            for group, stats in after.items()
        },
    }


def evaluate(checkout, root):
    root, checkout = root.resolve(), checkout.resolve()
    # Resolve both packages and the benchmark helper from the requested tree.
    sys.path.insert(0, str(checkout))
    spec = importlib.util.spec_from_file_location("comparison_rag", checkout / "scripts" / "riemann_rag.py")
    rag = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rag)
    from codecompass_slice.query_service import SliceQueryService

    modules = {}
    for name, module in tuple(sys.modules.items()):
        if name.split(".")[0] in {"codecompass_slice", "ananta_codecompass", "ananta_contracts"}:
            path = Path(module.__file__).resolve()
            modules[path.relative_to(checkout).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    if rag.scan_repository(root).manifest_hash != MANIFEST:
        raise ValueError(f"Expected clean grh-compact/src at {REV}")
    with tempfile.TemporaryDirectory() as tmp:
        index = Path(tmp) / "index.json"
        indexed = rag.RepositoryIndexer(repo_root=root, index_path=index).index()
        if indexed.manifest_hash != MANIFEST:
            raise ValueError("Corpus changed during indexing")
        service = SliceQueryService(repo_root=root, index_path=index)
        store = rag.CodeCompassGraphStore(index_path=index)
        chunks = rag.passages(root, store.load())
        engine = rag.Retrieval(chunks, store)
        suite = prompts(chunks)
        rows = []
        models = set()
        for prompt in suite:
            reply = service.query(prompt["q"], limit=5)
            if reply["manifest_hash"] != MANIFEST or reply.get("stale_sources"):
                raise ValueError("Stale result")
            if model := reply.get("semantic", {}).get("model"):
                models.add(model)
            if any(w.startswith("embedding_model_unavailable") for w in reply.get("warnings", ())):
                raise RuntimeError("Embedding model requested but unavailable")
            lean, files = reply.get("lean_evidence", []), reply["results"]
            row = dict(
                **prompt,
                lean=[x["id"] for x in lean],
                texts=[hashlib.sha256(x["text"].encode()).hexdigest() for x in lean],
                files=[x["path"] for x in files],
                snips=[[x["path"], s["line_start"], s["line_end"]] for x in files for s in x["snippets"]],
            )
            if prompt["kind"] in ("main", "extra"):
                row["bm25"], row["graph"] = engine.rank(prompt["q"])
            rows.append(row)
    if rag.scan_repository(root).manifest_hash != MANIFEST:
        raise ValueError("Corpus changed during evaluation")
    return dict(
        schema="codecompass.lean_comparison.v1",
        revision=REV,
        manifest=MANIFEST,
        k=5,
        implementation_sha256=digest(modules),
        suite_sha256=digest(suite),
        passages=len(chunks),
        summary=summaries(rows),
        models=sorted(models),
        rows=rows,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("checkout", "src", "output", "baseline"):
        parser.add_argument("--" + name, type=Path, required=name != "baseline")
    args = parser.parse_args()
    if args.baseline and args.output.resolve() == args.baseline.resolve():
        parser.error("Use a separate output file")
    report = evaluate(args.checkout, args.src)
    if args.baseline:
        report["comparison"] = compare(report, json.loads(args.baseline.read_text(encoding="utf-8")))
    args.output.write_text(json.dumps(report, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))


if __name__ == "__main__":
    main()
