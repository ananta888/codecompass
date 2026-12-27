# Arbeitsstand am 27. Dezember 2026

Der [Aufgabenplan](todo.codecompass-lean-xerj-training.json) enthält alle ursprünglichen Abnahmekriterien. **17 von 100 Aufgaben erfüllen ihre lokalen Kriterien.** Davon erfüllen **3 Aufgaben** auch alle zwingenden Voraussetzungen. Diese drei liegen auf dem kritischen Pfad mit insgesamt 67 Aufgaben. Die übrigen 14 zählen als teilweise erledigt. Keine der experimentellen Varianten hat eine Produktionsfreigabe.

| Bereich | Erledigt | Teilweise | Blockiert | Offen |
| --- | ---: | ---: | ---: | ---: |
| Lean | 3 | 29 | 4 | 0 |
| XERJ | 0 | 38 | 6 | 20 |
| Gesamt | 3 | 67 | 10 | 20 |

Jede Aufgabe enthält einen Befund unter `assessment`, vorhandene Belege oder dokumentierte Grenzen unter `evidence` und den nächsten Schritt unter `remaining`. Die ursprünglich vorgesehenen `deliverables` bleiben als Plan erhalten. Der Prozentwert zählt nur Aufgaben mit vollständig erfüllten Voraussetzungen. Das Feld `local_status` zeigt den isolierten Stand. Die Liste `local_criteria_met` enthält alle 14 Lean- und drei XERJ-Aufgaben, deren lokale Kriterien belegt sind. Eine teilweise Umsetzung erhält keinen geschätzten Anteil. Die Meilensteine fassen die Einzelstände zusammen. So sind alle vier lokalen Aufgaben von M11 erledigt. Für ihre übergreifende Abnahme fehlen noch Teile der Familien- und Datenschutzprüfung. `open_dependencies` benennt direkte Vorgänger mit offenen Kriterien.

## Was die Messungen zeigen

- Der [Archivabgleich](lean-training-gates.md) verbindet 394 Pfadeinträge mit 226 Modellaufrufen. Die erneute KI-Bewertung umfasst 60 Entwürfe. Keiner erhielt dadurch automatisch eine Trainingsfreigabe. Die [deutschen Referenzantworten](lean-teacher-targets.md) sind getrennte Entwicklungsdaten.
- Die [Beleganalyse](lean-visibility.md) verfolgt ausgewählte Textstellen bis in den Rollenprompt. Die [Kontrollen am Original](lean-claims.md) und die [getrennten Lean-Core-Familien](lean-family-holdout.md) messen wörtliche Übereinstimmung. Eine Prüfung der deutschen Erklärungen oder des vollständigen GRH-Projekts durch den Lean-Kernel steht aus.
- Die [Rollenversuche](lean-review-results.md) verwenden bekannte Fragen. Die [lexikalischen Adapter](lean-overlays.md) decken 794 Dateien ab. Ihre Anzahl und der Trainingsverlust erlauben keine Aussage über bessere Antworten.
- Der [lokale Suchpilot](xerj-lean.md) erreicht in allen drei Armen 12 von 12 Treffern mit Namen und 1 von 12 ohne Namen unter den ersten fünf. Die additive Variante hängt Treffer nur an freie Plätze an. Der [Dokumenttest](xerj-reader.md) prüft ein lokales Format an synthetischen Beispielen. Ein direkter Vergleich mit Reader-1 und JEV fehlt.

## Nächste Abnahmen

1. Neue, fachlich annotierte Familien von sämtlichen Entwicklungs- und Trainingsquellen trennen. Das [vorgeschlagene Protokoll](lean-evaluation-protocol.json) verlangt mindestens 100 unabhängige Familien. Der SHA-256 im Aufgabenplan identifiziert die Fassung. Er belegt keine rückwirkende Vorregistrierung.
2. Vor dem Blindlauf Modell- und Datenstände, Schwellen und Budgets festhalten. Löschung aller Ableitungen und leeren Rollenspeicher nachweisen. Die formale Prüfung des Originalprojekts separat dokumentieren.
3. Im Host zuerst Zugriffsrechte, Datenflüsse, Rückfall und Betrieb prüfen. Anschließend den Suchvergleich auf zusätzliche Korpora und echte Codeaufgaben ausweiten. Für Reader-1 und JEV fehlen verifizierte Schnittstellen und zugelassene Testbedingungen.
4. Die bisherige lokale Konfiguration beibehalten. Experimente in separaten Prozessen ohne dauerhafte Aktivierung ausführen. Für einen Rückwechsel den Versuchsprozess beenden und die vorherige Konfiguration ohne experimentelle Adapter, Rollenoptionen oder XERJ starten. Eine betriebliche Rückfallprobe und Freigabe durch die Verantwortlichen stehen aus.

## Prüfung des Plans

`python -m unittest tests.test_lean_workplan` prüft Zuordnungen, Abhängigkeiten, Belegpfade, Protokollhash und Summen offline. Die Schemaprüfung benötigt zusätzlich `jsonschema`. Diese Prüfung startet keine Modellserver und bewertet keine mathematische Antwort.
