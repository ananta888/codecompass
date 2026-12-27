# CodeCompass auf dem eigenen Python-Repository

Der Test misst, welche Quelldateien `SliceQueryService.query` unter fünf Treffern liefert. Er umfasst 48 festgelegte Suchanfragen zu konkreten Implementierungen und bewusst fehlenden Funktionen. Er läuft ohne Modell, Netzwerk und zusätzliche Python-Pakete.

## Wiederholung

Im Repository ausführen.

```bash
python scripts/core_benchmark.py --baseline
python scripts/core_benchmark.py
python -m unittest tests.test_core_benchmark
```

Der erste Aufruf verwendet den archivierten Indexer und Suchdienst. Der zweite verwendet die aktuelle Implementierung. Beide indizieren denselben entpackten Git-Baum in einem frischen temporären Verzeichnis. Ein isolierter Python-Prozess verhindert die Übernahme geladener Module. Jeder Durchlauf prüft die SHA-256-Werte von Archiv und Fragen vorab. Das Archiv enthält 101 Dateien aus dem Git-Baum `3c5fb93bfb7d096598eaea4966af985f57f118bd` von CodeCompass, Stand `f93af6f87d617919019f096ee990c7c7af87aaa7`. Es enthält den ursprünglichen Lizenztext. Die neuen Benchmarkdateien gelangen nicht in den Suchindex.

Die zwei Befehle ersetzen jeweils `reports/core-baseline.json` und `reports/core-current.json`. Die Berichte enthalten Dateirangfolgen je Frage, Quell- und Fragenprüfsummen, einen Fingerabdruck der geladenen CodeCompass-Module und die Manifest-ID. Bei Änderungen des Scanners kann die Manifest-ID trotz gleichen Quellarchivs abweichen. Die Rohdaten bleiben über die Fragen-ID mit `reports/core-questions.tsv` verknüpft.

## Ausgangswerte

| Fragengruppe | Auf Platz 1 | Mindestens ein Treffer unter 5 | Alle Zielpfade unter 5 |
|---|---:|---:|---:|
| Symbole S | 10/10 | 10/10 | 10/10 |
| Dateipfade F | 4/5 | 5/5 | 5/5 |
| Deutsche und englische Fragen Q | 12/15 | 13/15 | 13/15 |
| Zusammen SFQ | 26/30 | 28/30 | 28/30 |
| Mehrdeutige Namen A | 6/8 | 8/8 | 6/8 |

Sieben von zehn Negativfragen erhielten keine Treffer. Drei lieferten irrelevante Pfade. Das reine Ausbleiben von Treffern ist ein technisches Signal, keine fachliche Beurteilung einer Aussage.

## Auswertung

- Für eindeutige Ziele zählt der Ort der Definition. Ein bloßer Import oder Aufruf gilt als Fehlzuordnung.
- Bei mehrdeutigen Symbolen zählen die mit `|` verbundenen Implementierungen einschließlich Protokollen und lokalen Funktionen im Produktcode und den Wartungsskripten. Test-Fixtures werden weiterhin durchsucht und gelten als Ablenkung.
- `top1`, `hit` und `complete` messen, ob der erste Treffer, mindestens ein Treffer beziehungsweise alle verlangten Dateien passen. `recall` ist der mittlere Anteil gefundener Zielpfade. `rr` mittelt den Kehrwert der ersten passenden Rangposition. Fehlende Treffer gehen mit null ein. `empty` bewertet ausschließlich die zehn negativen Fragen.
- Die Ergebnisse betreffen genau diesen Quellstand und dieses vorab festgelegte Entwicklungsset. Es gibt keine Aussage über andere Repositories, unabhängige Nutzer oder die fachliche Qualität generierter Antworten. Für nachträglich auf den Fehlerfällen optimierte Verfahren ist ein weiterer verdeckter Test erforderlich.

## Überarbeitete Suche

| Messung | Ausgangsstand | Überarbeitung |
|---|---:|---:|
| Erstes Ergebnis stimmt, eindeutige Fragen | 26/30 | 30/30 |
| Innerhalb von fünf Ergebnissen | 28/30 | 30/30 |
| Alle gesuchten Dateien bei Mehrdeutigkeit | 6/8 | 8/8 |
| Leere Antwort bei fehlender Funktion | 7/10 | 10/10 |

Das Ranking wurde anhand dieser Fragen verbessert. Die Zahlen messen die Entwicklung auf dem eigenen Repository. Sie sind keine Prognose für fremde Projekte.

## Separater Versuch mit der Python-Standardbibliothek

Mit Python 3.12 und `python scripts/stdlib_check.py` reproduzierbar. Die 48 lokalen Dateien sind anhand ihrer Prüfsummen im Bericht identifizierbar. Der Test kopiert sie nur in ein temporäres Verzeichnis. Ein fehlender erwarteter Treffer zählt auch dann als Fehler, wenn die Funktion anders beschrieben werden könnte.

| Messung | Ausgangsstand | Erster Versuch | Nach Korrektur |
|---|---:|---:|---:|
| Richtiger Ersttreffer | 12/15 | 11/15 | 12/15 |
| Richtige Datei unter den ersten fünf | 13/15 | 12/15 | 13/15 |
| Korrekte leere Antwort | 1/4 | 2/4 | 2/4 |

Der erste Lauf steht in reports/core-stdlib-first.json. Danach wurden Dateinamenssignale und zusammengesetzte Bezeichner überarbeitet. Der zweite Lauf in reports/core-stdlib.json ist damit ebenfalls ein Entwicklungsergebnis. Unter anderem fehlen noch die Zuordnung von Shell-Mustern zu fnmatch und die Übersetzung freier deutscher Kalenderfragen. Der kleine Test zeigt keinen allgemeinen Zugewinn bei den positiven Fragen.

## Betrieb und Grenzen

- Nach einem Upgrade den Index einmal neu erzeugen. Das neue Dateiformat hinterlegt SHA-256 pro Datei. Bei alten Indexdateien unterbleibt die Ausgabe nicht verifizierbarer Ausschnitte mit dem Hinweis legacy_index_reindex.
- Das Feld source_changed_reindex meldet geänderte oder fehlende Kandidaten. Der Dienst liest die betroffenen Quellen pro Anfrage und prüft sie vor der Ausgabe. Das ist keine Hintergrundüberwachung des gesamten Repositories.
- Der Suchdienst kombiniert die bisherige Bewertung mit Bezeichnern, Dateipfaden, Häufigkeiten und knappen Dokumentationshinweisen. Die Werte sind Rangsignale, keine kalibrierten Wahrscheinlichkeiten. matched_ids und matched_signals zeigen, welche Stellen der Suche zugrunde liegen.
- Relative Imports, explizite Aliasse, Re-Exporte und direkt verschachtelte Hilfsfunktionen werden im Python-Graphen erfasst. Dynamische Imports, Neuzuweisungen und vererbte Aufrufe können weiterhin unaufgelöst bleiben. Aufrufkanten bleiben heuristisch.
- Der Scanner berücksichtigt eine Teilmenge verschachtelter .gitignore- und .codecompassignore-Regeln. Bekannte sensible Dateinamen und symbolische Links werden übersprungen. Das ersetzt keine Prüfung von Geheimnissen innerhalb regulärer Quelldateien.
