"""Small German grounded role-SFT experiment. No model or corpus download."""

import argparse
import hashlib
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
MODEL = "b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897"
MINI = "ac2d97712095a558e31573f62f466a3f9d93990898b0ec79d7c974c1780d524a"
# Each split isolates both the Lean file and the encyclopedia page.
SPLITS = {
    "train1": {
        186: "Primzahl",
        101: "Primzahl",
        24: "Reelle Zahl",
        48: "Geometrie",
        108: "Arithmetik",
        148: "Produkt (Mathematik)",
    },
    "train2": {
        66: "Exponentialfunktion",
        70: "Logarithmische Ableitung",
        75: "Restklasse",
        59: "Konvergenz (Mathematik)",
        61: "Dirichletreihe",
        79: "Norm (Mathematik)",
    },
    "validation": {34: "Komplexe Zahl", 91: "Spiegelung (Geometrie)", 38: "Dreiecksungleichung"},
    "test": {40: "Nullstelle", 5: "Monom", 18: "Polynom", 119: "Euler-Produkt"},
}
# Original explanations for the worked examples; the lesson file supplies questions and checks.
EXAMPLES = {
    186: "Zwischen 10 und 14 bleiben 11 und 13. Beide haben nur 1 und sich selbst als positive Teiler.",
    101: "Bei 12 = 2² · 3 zählt die Zweierlupe zwei Faktoren 2. Die Fünferlupe findet keinen.",
    24: "−7 liegt sieben Schritte von null entfernt. Die Schranke 8 gilt für −7 genauso wie für 7.",
    48: "2 mal 6 und 3 mal 4 ergeben je 12. Gleicher Flächeninhalt lässt verschiedene Formen zu.",
    108: "6 beseitigt die Nenner 2 und 3. Multipliziere beide Brüche mit 6, um ganze Zahlen zu erhalten.",
    148: "(1 + 2)(1 + 3) ergibt 1 + 2 + 3 + 6. Jede Wahl aus den Klammern liefert einen Beitrag.",
    66: "Bei k = s = 2 liefert die Flächenformel 2! geteilt durch 2³, also ein Viertel.",
    70: "Für f(z) = (z − 3)² ist f′(z)/f(z) abseits von 3 gleich 2/(z − 3). Nach Multiplikation mit z − 3 bleibt 2.",
    75: "Für M = 4 und k = 2 ist der Modul 4² = 16. "
    "Die Primzahl 17 lässt Rest 1. Das allein prüft das Fenster noch nicht.",
    59: "Addiere ½, ¼ und ⅛. Die Summe ist schon ⅞. Weitere Halbierungen führen gegen 1. "
    "Die Theta-Summe braucht eine eigene Abschätzung.",
    61: "Für n = 3 und s = 2 liefert der Faktor 1/nˢ genau 1/9. Ein Gewicht von 1 lässt ihn unverändert.",
    79: "Bei 12 ist der Möbius-Faktor null, denn 4 teilt 12. Auch ein Gewicht der Größe 1 verschwindet dadurch.",
    34: "Die Punkte (2, 1) und (2, 5) haben denselben Realteil. Aus der ersten Koordinate allein folgt die Höhe nicht.",
    91: "Spiegle (4, 1) an der reellen Achse. Du erhältst (4, −1). Genau das tut die komplexe Konjugation.",
    38: "5 und −5 ergeben zusammen 0. Ihre Beträge ergeben 10. Die zweite Rechnung erfasst beide Fehlergrößen.",
    40: "0,3 und 0,7 liegen symmetrisch zu 0,5. "
    "Erst der zusätzliche Ausschluss rechts schließt den linken Partner aus.",
    5: "Ersetze x in x³ durch x². Dann erhältst du (x²)³ = x⁶. Die beiden Exponenten werden multipliziert.",
    18: "x² − 1 zerfällt in (x − 1)(x + 1). Beide Faktoren haben positiven Grad.",
    119: "(2 · 3)(5 · 7) = (2 · 5)(3 · 7). Für unendliche Produkte muss man zusätzlich die Konvergenz prüfen.",
}


def digest(file):
    with file.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def pages_from(path):
    if path.name == "manifest.json":
        path = path.parent
    if path.is_dir():
        for shard in sorted(path.glob("part-*.json")):
            for article in json.loads(shard.read_text())["articles"]:
                yield dict(article, text=" ".join(section["text"] for section in article["sections"]))
    else:
        with path.open() as f:
            for line in f:
                yield json.loads(line)


def build(path):
    cards = {r["id"]: r for r in json.loads((ROOT / "docs/lean-cards.json").read_text())}
    wanted = {title for topics in SPLITS.values() for title in topics.values()}
    pages = {}
    for p in pages_from(path):
        if p["title"] in wanted:
            if p["title"] in pages and (
                pages[p["title"]]["revision"] != p["revision"] or pages[p["title"]]["text"] != p["text"]
            ):
                raise ValueError("ambiguous article revision")
            pages[p["title"]] = p
    if missing := wanted - set(pages):
        raise ValueError(f"missing articles {sorted(missing)}")
    used = {}
    for split, topics in SPLITS.items():
        for i, title in topics.items():
            c, p = cards[i], pages[title]
            rev = str(p["revision"])
            if not rev.isdecimal() or not p["text"].strip():
                raise ValueError("invalid Wikipedia provenance")
            excerpt = " ".join(p["text"].split())[:155].rsplit(" ", 1)[0].replace("<|", "‹|")
            for key in [c["key"].split(":")[1], title, rev, excerpt]:
                if used.setdefault(key, split) != split:
                    raise ValueError("split leakage")
            lead = re.split(r"(?<=[.!?])\s+", c["explanation"])[0]
            evidence = f"[0] {c['key'].split('::')[-1]}: {lead}\n[W1] {title}: {excerpt}…"
            examples = {
                "ananta": (c["question"], f"Lies zuerst „{title}“ als Hintergrund [W1]. Hier gilt: {lead} [0]"),
                "infinity": (c["question"], f"Beispiel: {EXAMPLES[i]} [0] Begriff: {title} [W1]."),
                "luna": (
                    c["test"],
                    f"{c['answer']} [0] „{title}“ erklärt den Hintergrund [W1], ersetzt aber keinen Beweis.",
                ),
            }
            for role, (q, a) in examples.items():
                yield dict(
                    i=i,
                    split=split,
                    role=role,
                    question=f"{role.capitalize()}\n{evidence}\n{q}",
                    answer=a,
                    lean=c["key"],
                    title=title,
                    revision=rev,
                    url="https://de.wikipedia.org/w/index.php?oldid=" + rev,
                    excerpt_sha256=hashlib.sha256(excerpt.encode()).hexdigest(),
                )


def run(model, path, out, port):
    from scripts.lean_lesson_head import train
    from scripts.lean_lesson_states import extract
    from viewer.export_head import export

    start = time.monotonic()
    identity = digest(model)
    if identity not in {MODEL, MINI}:
        raise ValueError("wrong GGUF")
    rows = list(build(path))
    out.mkdir(parents=True, exist_ok=False)
    report = dict(model=identity, cards=digest(ROOT / "docs/lean-cards.json"), roles={}, sources=[])
    for role in ["ananta", "infinity", "luna"]:
        data = out / (role + ".jsonl")
        states = out / (role + ".npz")
        head = out / role
        subset = [r for r in rows if r["role"] == role]
        data.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in subset))
        extract(data, port, model, states)
        train(model, states, head)
        result = json.loads((head / "report.json").read_text())
        best = min([1, 2], key=lambda j: result["checkpoints"][j]["validation"]["nll"])
        adapter = out / (("wiki-mini-" if identity == MINI else "wiki-") + role + ".gguf")
        export(model, head / f"lesson-{best}.npz", adapter)
        result.update(exported=best, gguf_sha256=digest(adapter))
        report["roles"][role] = result
        print(role, "finished", time.monotonic() - start, flush=True)
    report["sources"] = [{k: v for k, v in r.items() if k not in ("question", "answer", "role")} for r in subset]
    report["seconds"] = time.monotonic() - start
    (out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("model", "path", "out"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--port", default=19349, type=int)
    run(**vars(cli.parse_args()))
