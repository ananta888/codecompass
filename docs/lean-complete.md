# Der vollständige Lernkorpus

Alle 7.088 im Quellstand erkannten Sätze und Hilfssätze sind einer deutschen Erklärung zugeordnet. 6.346 davon findet die statische Suche vom Hauptsatz aus. Bei den übrigen 742 bleibt offen, welche Rolle sie für den Hauptsatz spielen. Der Graph folgt Namen und Importen. Eine Prüfung aller mathematischen Abhängigkeiten durch den Lean-Kernel steht aus.

| Gruppe | Sätze | Lernmaterial |
| --- | ---: | --- |
| [Einstieg](lean-lessons.md) | 11 | Zwölf Lektionen einschließlich einer zusätzlichen Definition, 19 einfache Lean-Beispiele |
| [Erster Durchgang](lean-200.md) | 200 | Eigene Fragen, Antworten und 200 in Lean geprüfte Beispiele |
| [Erweiterung](lean-1000-audit.json) | 1.000 | Je 125 pro Gebiet, 625 in Lean geprüfte Rechnungen und kleine Modelle |
| Weitere Sätze mit statischem Verweisweg | 5.137 | Deutsche Kurzfassungen und Zuordnungstests |
| Weitere Sätze ohne diesen Weg | 740 | Deutsche Kurzfassungen und Zuordnungstests |

Die Erklärungen sind von KI erstellte Entwürfe. Teilweise erklären sie einen einzelnen wichtigen Schluss unter den Voraussetzungen im Original. Die Zuordnungstests fragen nach der vorgesehenen Erklärung zu einem Satz. Bei ähnlichen Sätzen können mehrere Antworttexte sinnvoll erscheinen. Das ist keine Bewertung des Verständnisses durch Schüler. Die Rechnung am Beispiel beweist weder die deutsche Übersetzung noch den Originalsatz.

## Quellen und Dateien

Die [kompakte Ausgabe](https://github.com/lsernau/grh-lean/tree/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact) stammt aus dem Projekt von Levent Alpöge und der Überarbeitung von Anthropic. Die [Quellprüfung](lean-complete-audit.json) umfasst 780 Dateien mit Sätzen in einem Bestand von 794 Lean-Dateien. Die erste Kartennummer der Ergänzung ist 1201. Nummern identifizieren die Karten, die Schlüssel zusätzlich Name, Dateipfad und Originalzeile. Die Optionen enthalten Kartennummern. Die eigene Nummer ist die Sollantwort.

[1.201–2.200](lean-complete-0.jsonl) · [2.201–3.200](lean-complete-1.jsonl) · [3.201–4.200](lean-complete-2.jsonl) · [4.201–5.200](lean-complete-3.jsonl) · [5.201–6.200](lean-complete-4.jsonl) · [6.201–7.077](lean-complete-5.jsonl)

## Tests reproduzieren

Mit Python 3.11 oder neuer im CodeCompass-Verzeichnis. SRC bezeichnet das Verzeichnis grh-compact/src der genannten Revision. Die Ausgabeordner müssen neu sein. Die Beispielprüfungen liefen mit Lean 4.19. Der eigentliche Quellbestand verweist auf Lean 4.35. Das Projekt wurde für diese Auswertung nur statisch eingelesen.

```sh
python scripts/lean_card_check.py --repo "$SRC" --lean --output "$OLD"
python scripts/lean_thousand.py --repo "$SRC" --output "$WORK"
python scripts/lean_complete_corpus.py "$SRC" --output "$CACHE"
python -m unittest tests.test_lean_card_check tests.test_lean_thousand tests.test_lean_complete
```

## Training

[Modelle und Hardware](lean-modelle.md) · [Qwen und Dory](lean-dory.md) · [Quellprüfung](lean-complete-audit.json)

Die Ausgabeschicht erhält in Python eine Korrektur mit Rang acht. Die Grundgewichte bleiben unverändert. Die NPZ-Dateien benötigen die passenden Modellzustände und das ursprüngliche GGUF. Sie sind keine direkt mit llama.cpp ladbaren LoRAs. Jede Datei enthält den gesamten aktuellen Ausgabekopf als Differenz zu den Grundgewichten. Im Betrieb wird jeweils eine Korrektur auf unveränderte Logits angewandt. Die beiden Modelle haben getrennte Adapter.

Die erste Auswertung vergleicht acht einzelne Fachadapter mit einem gemeinsamen Stand über die ersten 1.200 Karten. Als Start dienen die zwölf Einstiegslektionen. Die Testfragen beziehen sich in dieser Phase auf bekannte Karten. Der zweite Vergleich verwendet neue Sätze und hält komplette Dateien zurück. Aus den 5.877 neuen Beispielen gehen 5.348 ins Training, 295 in die Auswahl der Epoche und 234 in den Test. Sämtliche Originaldateien der früheren Karten sind aus den neuen Validierungs- und Testgruppen ausgeschlossen. Die Aufteilung steht in der Spalte stage der JSONL-Dateien. Die Rohdaten der Zustandserfassung benutzen vorläufige Gruppen. Beim Training gilt die endgültige Zuordnung über die ID. Das schließt eine Kenntnis im Vortraining der Grundmodelle nicht aus.

Beim Sprachmodelltest ist der bisherige Teil der richtigen Antwort vorgegeben. Erfasst werden die Wahrscheinlichkeit des nächsten Tokens, die Treffer des wahrscheinlichsten Tokens und vollständig getroffene Folgen. Die Eingabe der Kurzfassungen ist der Satzname mit einer deutschen Aufforderung. Mehrdeutige Namen erhalten bei Wiederholung eine Quellangabe. Der Test misst keine frei formulierten Erklärungen. Nach dem unabhängigen Test wird vom selben Ausgangsstand aus erneut mit allen Sätzen trainiert. Für diesen letzten Stand gibt es damit keinen unabhängigen Test auf diesen Aufgaben mehr.

### Lokale Ausführung

Der Versuch verwendet einen eigenen llama-server je Modell mit `--embedding --pooling none --no-warmup --no-repack -np 1 -c 1024 -b 256 -ub 256 -fa on`, auf der Loopback-Adresse. Bei Dory kommen zwei Schleifen mit last_loop zum Einsatz. NumPy, gguf und SciPy sind zusätzlich erforderlich. Das private Lernpaket liefert die Elternstände und die Lerntexte. Die Modellgewichte und die unkomprimierten Zustände sind nicht enthalten. Die gespeicherten Zustände werden aus den Texten und dem exakt passenden GGUF erzeugt. Die Dateinamen sind im folgenden Beispiel verbindlich für die Trainingsskripte.

```sh
# MODEL ist qwen oder dory. GGUF, PORT und Ordner je nach Lauf setzen.
python scripts/lean_lesson_states.py "$OLD/school25.jsonl" "$PORT" "$GGUF" "$OLD/$MODEL-school25.npz"
for j in {0..3}; do
  python scripts/lean_lesson_states.py "$OLD/data26$j.jsonl" "$PORT" "$GGUF" "$OLD/$MODEL-states26$j.npz"
done
for j in {0..7}; do
  python scripts/lean_lesson_states.py "$WORK/data27$j.jsonl" "$PORT" "$GGUF" "$WORK/$MODEL-s$j.npz"
done
python scripts/lean_joint_head.py "$GGUF" "$OLD" "$WORK" "$MODEL"
for j in {0..58}; do
  python scripts/lean_lesson_states.py "$CACHE/data$j.jsonl" "$PORT" "$GGUF" "$CACHE/$MODEL-$j.npz"
done
python scripts/lean_complete_train.py "$MODEL" "$GGUF" "$OLD" "$WORK" "$CACHE"
```

Für die Einzelläufe wird je Gebiet lean_lesson_head.py mit der Zustandsdatei, dem neuen Zielordner und dem Elternadapter aufgerufen. Für Qwen ist das lesson-1.npz aus qwen-schoolhead25, für Dory lesson-2.npz aus dory-schoolhead25. Das gemeinsame Training speichert den geprüften Zwischenstand als heldout.npz und das Ergebnis mit allen Karten als all.npz. Die Auswahl der Epoche erfolgt über den kleinsten mittleren logarithmischen Verlust der Validierungsgruppe. Die erste Projektion verwendet das gesamte Vokabular. Für das wiederholte Training werden die ausgewählten Logits in halber Genauigkeit zwischengespeichert, für den Test in einfacher Genauigkeit.
