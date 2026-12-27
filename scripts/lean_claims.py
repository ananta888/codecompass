"""Replay 12 lexical Lean controls on a pinned snapshot. No LLM and no automatic project execution.

Example: python scripts/lean_claims.py --repo path/to/grh-compact/src --output facts.json
The input is the published development set, not a held-out test of mathematical reasoning.
"""

import argparse
import json
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from codecompass_slice.lean_claims import Claim, Snapshot, check, resolve  # noqa: E402
from codecompass_slice.lean_project_check import check_project  # noqa: E402

REVISION = "72fead102f663d5c7a407964a13dc0cf9d977207"
FILES = {
    "Main.lean": "e831c518e29e2f1bc06965cda6fed7a8ea77740915c64fdbb96639126ff1c013",
    "New/Main.lean": "b6b285737cc0c306f380442eae279fd3127693c1074e7978d80f8ffd14f4078e",
    "New/Endgame/OneSidedCriterion.lean": "a36c9c112b0455f6e4d16a3b2c115cd33e2860b9bba5543082b91c0364ccb502",
    "Lib/General/NumberTheory/ZeroSymmetry.lean": "d7bacd5f82387d50694a9b34eba97b444cc89cf7c394acb8c2c92add3fb65fb7",
    "New/Endgame/PrimeError.lean": "2c82bf09ecc6ab9810f456a8e6ab15c79460c19d31c33abec2612d8667240ec5",
}
# Literal changes, including plausible nested terms, lost conditions and a dropped factor.
CHANGES = {
    1: ("direct_alias", "riemannHypothesis", "New.zeta_zeros_on_line New.grh"),
    2: ("proof_term", "New.grh", "New.zeros_on_line"),
    3: ("signature", "DirichletLNonvanishingRightOfHalf", "DirichletLZerosOnLine"),
    4: ("signature", "8 * ε", "6 * ε"),
    5: ("signature", "D.logB ^ 2", "D.logB ^ 3"),
    6: ("signature", "β < ρ.re", "β ≤ ρ.re"),
    7: ("signature", "(h : DirichletLNonvanishingRightOfHalf) ", ""),
    8: ("proof_term", "LFunction_eq_zero_re", "riemannZeta_eq_zero_re"),
    9: ("signature", "s.re ≠ 0", "s ≠ 0"),
    10: ("signature", "z ≤ A", "z < A"),
    11: ("proof_term", "- x.log", "+ x.log"),
    12: ("signature", "≤ 2 * rexp v", "≤ rexp v"),
}


GERMAN = {
    1: "Warum wird der Satz über Realteile der Zetafunktionsnullstellen direkt übernommen?",
    2: "Wie folgt die Riemannsche Vermutung aus Spiegelung und Nullstellenfreiheit?",
    3: "Wie benutzt der Beweis die Primzahlfehlerschranke und das analytische Kriterium?",
    4: "Wie wird der Exponent der asymptotischen Fehlerschranke bestimmt?",
    5: "Welche zwei geometrischen Schranken werden vor der Kürzung kombiniert?",
    6: "Wozu dienen der quadratische Twist und der Satz von Landau?",
    7: "Warum liegen die Nullstellen im offenen Streifen auf der Mittellinie?",
    8: "Wie folgt der Spezialfall für primitive Charaktere aus dem allgemeinen Satz?",
    9: "Wie wird das Nullstellenargument auf primitive Charaktere reduziert?",
    10: "Wie entsteht die Summe aus den Definitionen der Gewichte?",
    11: "Welche Gewichte und logarithmischen Terme enthält der Primzahlfehler?",
    12: "Wie ergeben Einzelschranke und Dreiecksungleichung die Abschätzung der gewichteten Summe?",
}

LANDAU_HASH = "e35bde1b697d2574c802a39830eef54e6bddc34d44ecd644aebc0cc99d83107e"
LONG_SOURCES = {
    "lean:Lib/Analytic/Landau/PolarLandau.lean:88::IsPolar.landau": LANDAU_HASH,
    "lean:New/Data/DataExist.lean:49::exists_data": "2bec9ae60fca331a0f6de1181a3d0f8bd2910cda0d8bad79a70dad3eaf02fc1f",
    "lean:New/Endgame/PrimeError.lean:69::isPolar_primeError": FILES["New/Endgame/PrimeError.lean"],
}


def long_source_controls(snapshot):
    results = []
    for key, digest in LONG_SOURCES.items():
        text = snapshot.read(key).text
        prefix = "".join(text.splitlines(keepends=True)[:40])[:2000]
        clipped = snapshot.read(key, budget=len(prefix.encode()))
        if clipped.text != prefix or clipped.span.file_sha256 != digest or clipped.facts():
            raise ValueError("Unexpected long-source control")
        full = snapshot.reload(clipped)
        if full.text != text or snapshot.verify(full.span) != full:
            raise ValueError("Reload mismatch")
        results.append(
            dict(
                key=key,
                clipped_characters=len(prefix),
                full_characters=len(text),
                full_lines=len(text.splitlines()),
                clipped_id=clipped.span.id,
                reloaded=dict(id=full.span.id, **asdict(full.span)),
            )
        )
    return results


def run(repo, pairs, repository="lsernau/grh-lean", inventory=None):
    if repository != "lsernau/grh-lean":
        raise ValueError("Unexpected repository")
    snapshot = Snapshot(repo, repository, REVISION)
    cases = pairs["cases"]
    if sorted(r["i"] for r in cases) != sorted(CHANGES):
        raise ValueError("Expected the development questions exactly once")
    results = []
    totals = Counter()
    for row in cases:
        key = row["ids"][0]
        if row["revision"] != REVISION or key.split(":")[1] not in FILES:
            raise ValueError("Unpinned input")
        source = snapshot.read(key)
        span = source.span
        if span.file_sha256 != FILES[key.split(":")[1]]:
            raise ValueError("Source file changed")
        rule, original, replacement = CHANGES[row["i"]]
        literal = source.facts()[rule]
        if literal.count(original) != 1:
            raise ValueError("Contrast is not unique")
        altered = literal.replace(original, replacement)
        visible = {span.id: span}
        controls = []
        name = key.split("::")[-1]
        anchor = Claim("symbol", "identifier", name, span.id)
        for gold, value in (("supported", literal), ("contradicted", altered), ("insufficient_evidence", literal)):
            probe = Claim("literal", rule, value, span.id, ("symbol",))
            verdict = check(snapshot, [anchor, probe], {} if gold == "insufficient_evidence" else visible)["literal"]
            if verdict["verdict"] != gold:
                raise RuntimeError("Unexpected source control verdict")
            controls.append(dict(gold=gold, **verdict))
            totals[gold] += 1
        targets = {}
        if inventory is not None:
            for label, query in [
                ("named", name),
                ("short", name.split(".")[-1]),
                ("question", row["q"]),
                ("without_name", row["q"].replace(name, "")),
                ("german_paraphrase", GERMAN[row["i"]]),
            ]:
                hit = resolve(query, inventory)
                targets[label] = dict(status=hit["status"], exact=hit["key"] == key, count=len(hit["candidates"]))
        results.append(
            dict(
                i=row["i"],
                source=dict(id=span.id, **asdict(span)),
                lookup=targets,
                levels=dict(
                    question=row["q"],
                    german_query=GERMAN[row["i"]],
                    statement=source.facts()["signature"],
                    literal=literal,
                    origin=span.id,
                    generated_explanation=False,
                ),
                controls=controls,
                answer_verified=False,
            )
        )
    return dict(
        schema="codecompass.lean_lexical_controls.v1",
        scope="lexical_source_only",
        revision=REVISION,
        totals=dict(totals),
        cases=results,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--pairs", type=Path, default=ROOT / "docs/lean-dory-answers.json")
    parser.add_argument(
        "--index", type=Path, help="Local CodeCompass semantic index for optional name-resolution checks"
    )
    parser.add_argument("--repository", default="lsernau/grh-lean")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--axioms", type=Path, help="Separate audit of trusted, already built Main module")
    parser.add_argument(
        "--trust-project", action="store_true", help="Allow execution of Lake and imported Lean modules"
    )
    args = parser.parse_args()
    inventory = None
    if args.index:
        inventory = [
            n["id"] for n in json.loads(args.index.read_text())["semantic_nodes"] if n.get("language") == "lean"
        ]
    result = run(args.repo, json.loads(args.pairs.read_text()), args.repository, inventory)
    snapshot = Snapshot(args.repo, args.repository, REVISION)
    result["long_sources"] = long_source_controls(snapshot)
    result["formal_scope"] = dict(
        expected_toolchain="leanprover/lean4:v4.35.0",
        compiled_module_present=(args.repo.parent / ".lake/build/lib/lean/Main.olean").is_file(),
        source_build_equivalence_verified=False,
        semantic_proof_replayed=False,
        requested_names=[c["source"]["key"].split("::")[-1] for c in result["cases"]],
        graph_certificate_reused=False,
    )
    result["compiled_audit_status"] = "not_requested"
    if args.axioms:
        if not args.trust_project:
            parser.error("--axioms requires --trust-project")
        names = result["formal_scope"]["requested_names"]
        audit = check_project(args.repo.parent, "Main", names, trusted=True)
        audit.update(declared_source_revision=REVISION, **result["formal_scope"])
        for entry in audit["checked"]:
            entry["source_span_id"] = next(
                c["source"]["id"] for c in result["cases"] if c["source"]["key"].split("::")[-1] == entry["name"]
            )
        with args.axioms.open("x", encoding="utf-8") as fp:
            json.dump(audit, fp, ensure_ascii=False, indent=2)
        result["compiled_audit_status"] = audit["status"]
    with args.output.open("x", encoding="utf-8") as fp:
        json.dump(result, fp, ensure_ascii=False, indent=2)
        print(file=fp)
    print(result["totals"])


if __name__ == "__main__":
    main()
