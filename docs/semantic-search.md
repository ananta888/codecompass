# Mehrsprachige Suche in CodeCompass

CLI und MCP nutzen beide die Abfrage `SliceQueryService.query`. Wer mathematische Begriffe oder die Lean-Referenzsuche benötigt, kann direkt mit der Standardinstallation beginnen. Für die mehrsprachigen neuronalen Embeddings auf der CPU einmalig im Repository ausführen.

```bash
python -m pip install '.[embeddings]'
export CODECOMPASS_MODEL_DIR="$HOME/.cache/codecompass/model"
python scripts/install_minilm.py "$CODECOMPASS_MODEL_DIR"
python -m codecompass_slice index --repo ../grh-lean/grh-compact/src --index ../graph.json
python -m codecompass_slice query --repo ../grh-lean/grh-compact/src --index ../graph.json \
  --question 'Wo liegen die Nullstellen der Zetafunktion?' --limit 5 --pretty
```

Der MCP-Prozess benötigt dieselbe Umgebungsvariable. Der Installer lädt nur das [festgelegte Modell](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/tree/e8f8c211226b894fcb81acc59f3b34ba3efd5f42) und den Tokenizer. Beide SHA-256-Werte werden vor der Verwendung geprüft. Die Abfragen selbst laufen offline. Mit `CODECOMPASS_MODEL_DIR=off` oder ohne diese Variable bleibt die Suche ohne neuronales Modell aktiv. Ein fehlender oder falsch konfigurierter Modellpfad erzeugt bei der semantischen Suche eine Warnung. Der Vergleich bricht in diesem Fall ab.

## Was wird verglichen?

1. Eindeutige Bezeichner und explizite Pfade behalten ihren eigenen Suchweg. Bei natürlichsprachlichen Fragen bildet CodeCompass aus der Frage, den Namen, den Signaturen und direkt referenzierten Symbolen gewichtete Merkmale. Die [mathematischen Begriffe](concepts.md) liefern kanonische Namen und eine Hierarchie von Fachgebieten. Seltene Merkmale zählen stärker.
2. Optional bildet die quantisierte ONNX-Variante von MiniLM für die Frage und jeden zerlegten qualifizierten Symbolnamen getrennte Einheitsvektoren mit 384 Komponenten. Die ersten 128 Tokens inklusive Start und Ende gehen in den maskierten Mittelwert ein. Lange Eingaben werden abgeschnitten. Ganze Quelldateien werden nicht eingebettet. Die Kosinusähnlichkeit ergänzt die gewichteten Merkmale. Für die mathematischen Aliaslisten gibt es vier Sprachen. Die Sprachabdeckung des Modells ist davon unabhängig.
3. Der Dateirang kombiniert diese Signale mit der bisherigen Suche. Auch semantisch gefundene Dateien ohne wörtliche Übereinstimmung bleiben zugelassen. `semantic.hits` nennt die beteiligten Symbole der Ergebnisdateien. `cosine` ist nur bei berücksichtigten Modelltreffern gesetzt. Die Scores sind relative Rangwerte. Sie sind keine Wahrscheinlichkeiten.
4. Bei Lean dienen mehrere passende Deklarationen als Startpunkte der [Graphsuche](graph-evidence.md). Sie liefert in `lean_evidence` überprüfbare Quellausschnitte. Die Erkennung von Referenzen ist heuristisch. Zur Prüfung der mathematischen Aussage bleibt der Lean-Kernel erforderlich.

## Betrieb und Datenschutz

Beim ersten semantischen Zugriff auf einen Index baut der Dienst die Merkmale auf. Nach einer Neuindexierung wird der Suchindex beim nächsten Zugriff aktualisiert. Der Vektorcache liegt unter `$XDG_CACHE_HOME/codecompass/minilm-v2.sqlite`, standardmäßig in `~/.cache/codecompass`. Er enthält Hashes und Vektoren der Symbolnamen, keine Fragen oder Quelltexte. Vektoren können Rückschlüsse auf die Symbole zulassen. Das Verzeichnis sollte privat bleiben. Zum Löschen bei beendetem Dienst die Datenbank entfernen. Jeder eindeutige Name wird einzeln kodiert, damit die dynamische Quantisierung unabhängig von anderen Eingaben bleibt. Unveränderte Namen können projektübergreifend aus dem lokalen Cache geladen werden. Die Modellgewichte und der Cache gehören nicht ins Git-Repository.

[Messverfahren und Vergleich](lean-comparison.md)
