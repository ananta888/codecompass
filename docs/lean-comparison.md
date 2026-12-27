# Lean-Suche zwischen zwei CodeCompass-Versionen vergleichen

Das Programm verwendet die normale Abfrage `SliceQueryService.query(question, limit=5)` im angegebenen CodeCompass-Verzeichnis. Für jeden Lauf wird ein eigener Index in einem temporären Verzeichnis erzeugt. Der Vergleich benötigt Python 3.12 und lokale, vertrauenswürdige Quellstände. Das Programm lädt Python-Code aus dem gewählten Checkout. Es benötigt weder ein Sprachmodell noch eine Lean-Installation.

## Messergebnis vom 27. Dezember 2026

794 Lean-Dateien und 10.246 Deklarationen, jeweils 248 identische Abfragen. Die Spalten zeigen die alte Version, die neue Suche ohne neuronales Modell und die neue Suche mit lokalem MiniLM. Die Dateisuche zählt Treffer unter den ersten fünf Dateien. Der Lean-Recall misst den mittleren Anteil der angeforderten Deklarationen unter fünf Belegen. [Alle Gruppen und Kennzahlen](lean-results.json)

| Gruppe | Datei vorher | Ohne Modell | Mit Modell | Lean-Recall vorher | Ohne Modell | Mit Modell |
|---|---:|---:|---:|---:|---:|---:|
| Benannte Beweisfragen | 12/12 | 12/12 | 12/12 | 100,0 % | 100,0 % | 100,0 % |
| Deutsch | 0/12 | 7/12 | 7/12 | 0,0 % | 49,3 % | 49,3 % |
| Englisch | 8/12 | 12/12 | 12/12 | 0,0 % | 66,0 % | 58,3 % |
| Zusatzfragen | 5/12 | 4/12 | 7/12 | 0,0 % | 8,3 % | 16,7 % |
| Exakter Name | 100/100 | 100/100 | 100/100 | 100,0 % | 100,0 % | 100,0 % |
| Zerlegter Name | 99/100 | 100/100 | 100/100 | 0,0 % | 99,0 % | 100,0 % |

Die erste Implementierung verlor semantische Treffer ohne gemeinsamen Wortlaut im Dateiranking. Nach der Korrektur wurden alle Gruppen erneut gemessen. Die Zusatzfragen waren vorab festgelegt, ihre aggregierten Ergebnisse waren bei der Überarbeitung bekannt. Beim ersten Versuch mit Modell lagen bei diesen Fragen 4 von 12 Zieldateien unter den ersten fünf. Im letzten Versuch waren es 7 von 12. Auf Rang eins verschlechterte sich die Suche gegenüber dem alten Stand von 2 auf 1. Bei den englischen Umschreibungen war der Lean-Recall ohne MiniLM höher. In der deutschen Gruppe stammt der Anstieg der Dateitreffer bereits aus der Suche ohne Modell. Die kleine Stichprobe erlaubt keine Aussage über allgemeine Sprachqualität.

Die zwölf benannten Aufgaben liefern unveränderte Lean-IDs und Textprüfsummen. Getestet wurde die Suche, keine generierten Antworten und keine formale Beweisprüfung. Für den Lauf mit Modell zuerst [MiniLM einrichten](semantic-search.md), dann den zweiten Befehl in der Reproduktion mit gesetztem `CODECOMPASS_MODEL_DIR` ausführen. Für den Vergleich ohne Modell denselben Befehl mit `CODECOMPASS_MODEL_DIR=off` und einer anderen Ausgabedatei ausführen. Python 3.12, ONNX Runtime 1.23.2, Tokenizers 0.22.1, NumPy 2.3.5. Die Trainingsdaten des Modells wurden nicht verändert.

## Reproduktion

Als Referenz dient CodeCompass `21300f22fccff5b8b77ac97da25a1c47b3b40a8e`. Der Korpus ist `grh-compact/src` aus `lsernau/grh-lean` bei `72fead102f663d5c7a407964a13dc0cf9d977207`. Beide Versionen müssen den gleichen Quellmanifest-Hash liefern. Im Verzeichnis der neuen Version mit zwei getrennten Python-Prozessen ausführen.

```bash
python -B scripts/lean_comparison.py --checkout ../before --src ../grh-lean/grh-compact/src --output ../prior.json
python -B scripts/lean_comparison.py --checkout . --src ../grh-lean/grh-compact/src --output ../after.json --baseline ../prior.json
python -B -m unittest tests.test_lean_comparison
```

Die JSON-Dateien enthalten je Frage die erwarteten Lean-IDs, gefundene Dateien, Zeilenbereiche, gefundene Lean-IDs und SHA-256 der Lean-Ausschnitte. Sie enthalten keinen Beweistext. Die Vergleichsausgabe zeigt in `comparison.delta_pp` die Differenzen in Prozentpunkten. `unchanged_lean_by_kind` zählt Fragen mit identischen Lean-IDs, Reihenfolgen und Texthashes, einschließlich beidseitig leerer Trefferlisten.

## Fragen und Auswertung

| Gruppe | Größe | Fragestellung |
|---|---:|---|
| main und extra | 8 + 4 | Bisherige Aufgaben mit benannten Deklarationen |
| de und natural | 12 + 12 | Deutsche und englische Umschreibungen derselben Ziele |
| exact und split | 100 + 100 | Deterministisch ausgewählte Namen und getrennt geschriebene Wortbestandteile |
| blind_de und blind_en | 6 + 6 | Zusätzliche Fragen zu anderen Deklarationen, vor dem ersten Lauf festgelegt |

Die Kontrollsumme der ersten 236 Aufgaben erfasst Fragen, Gruppen und erwartete IDs in der ursprünglichen Reihenfolge. Der Lauf bricht bei Abweichungen ab. Bei exakt 10.246 Deklarationen in der Referenz stimmen alle ersten 236 Ergebniszeilen mit dem vorausgegangenen Vergleich für diese Version überein. Die zwölf neuen Aufgaben haben jeweils ein eindeutiges Einstiegsziel. Keines davon gehört zu den ursprünglichen Zielmengen. Der Name „blind“ beschreibt die Trennung der Ziele vor der Messung. Die Fragen stehen öffentlich im Skript und sind kein dauerhaft verdeckter Test. Die Eingruppierung wurde anhand des Quelltexts vorgenommen. Eine unabhängige Bestätigung durch Mathematiker steht aus.

Alle Kennzahlen außer `n` sind Prozentwerte. Die Dateikennzahlen `first` und `hit5` beziehen sich auf die erste erwartete Deklaration. `files` misst den Anteil aller unterschiedlichen erwarteten Dateien. `seed_snip` verlangt die Startzeile der ersten Deklaration in einem Ausschnitt der richtigen Datei. `snips` misst den mittleren Anteil aller erwarteten Startzeilen in den Ausschnitten. `lean` und `lean3` messen den mittleren Anteil der Ziel-IDs unter den ersten fünf beziehungsweise drei Lean-Treffern. Die Gruppen `known` und `blind` fassen jeweils beide zugehörigen Teilgruppen zusammen.

Beim Referenzlauf standen für die zwölf neuen Fragen zwei richtige Dateien auf Platz eins und fünf unter den ersten fünf Treffern. Vier Fragen lieferten die gesuchte Startzeile. Die separate Lean-Suche traf keine der zwölf Ziel-IDs. Da mehrere Aufgaben auf dieselbe Datei zielen, reichen diese Zahlen für eine erste Fehleranalyse. Sie belegen weder allgemein bessere Antworten eines Sprachmodells noch die mathematische Gültigkeit eines Beweises.
