# Lean-Härtetest mit getrennter Belegprüfung

**Keine der drei Varianten lieferte eine vollständige Antwort.** Dory erzielte beim zweiten Überarbeiten die meisten Teilpunkte. Die einzige vom System ausgewählte Antwort erklärte die Anwendung der Nichtverschwindensannahme, ließ aber die Spiegelung und den Geltungsbereich für nichttriviale Nullstellen aus. Sie erreichte 2 von 4 Punkten. Alle anderen Endergebnisse waren Enthaltungen.

[Einzelantworten, Quellen und Bewertungen](lean-review-answers.json) · [Vergleichslauf](lean-dory-results.md) · [Reproduktion](lean-ops.md) · [Modellübersicht](lean-modelle.md)

## Entwürfe im Vergleich

Die zwölf Fragen, Quellrevisionen und Beleg-IDs stimmen mit dem früheren Versuch überein. Pro Frage vergab eine KI jeweils einen Punkt für den zentralen Schluss (K), ein relevantes Detail (D), passende Belege (B) und Verlässlichkeit (V). Die vier Spalten zählen jeweils höchstens zwölf Punkte. Die Bewertung ist eine nachträgliche Diagnose. Eine Enthaltung kann nur den Verlässlichkeitspunkt erhalten. Die Tabelle bewertet die Texte vor der endgültigen Auswahl.

| Entwurf | K | D | B | V | Gesamt | Vorher |
|---|---:|---:|---:|---:|---:|---:|
| Qwen erster Entwurf | 0 | 10 | 1 | 0 | 11/48 | 15/48 |
| Qwen unabhängiger Kritiker | 0 | 9 | 4 | 0 | 13/48 | 12/48 |
| Dory erste Überarbeitung | 1 | 11 | 6 | 0 | 18/48 | 11/48 |
| Zurück zu Qwen 0,6 | 1 | 11 | 3 | 0 | 15/48 | 13/48 |
| Bei Dory bleiben 0,6 | 1 | 11 | 8 | 1 | 21/48 | 11/48 |
| Zurück zu Qwen 0,8 | 0 | 10 | 3 | 0 | 13/48 | – |

Dory verbesserte sich im direkten Vergleich mit der Rückkehr zu Qwen bei fünf Fragen. Sieben waren punktgleich. Der zentrale Schluss gelang beiden nur einmal. Die höheren Punktzahlen erklären sich hauptsächlich durch passendere Belege. Die frühere Auswertung des Kritikers stammt aus der [Nachbewertung](lean-training-gates.md).

**Temperatur.** Mit 0,8 änderte sich der Wortlaut gegenüber 0,6 in acht Fällen. Ein Ergebnis wurde besser, eines schlechter und zehn blieben punktgleich. Frage 1 verlor drei Punkte. Der wärmere Versuch behauptete fälschlich das Verschwinden der Zetafunktion im gesamten Streifen. Bei nur zwölf bekannten Fragen und einem Seed bleibt 0,6 die vorsichtigere Voreinstellung.

## Ablauf und Grenzen

Qwen3-1.7B begann jede Aufgabe. Dory 2.0-4B übernahm die erste Überarbeitung mit zwei internen Durchläufen. Alle zwölf Fragen erreichten die externe dritte Runde. Kritiker und Prüfer blieben bei Temperatur null. Die drei Pfade benötigten 162, 170 und 159 Modellaufrufe. Die ersten 144 Aufrufe waren gemeinsam. Damit ergeben sich 188 verschiedene abgeschlossene Aufrufe für das ursprüngliche Paar gegenüber zuvor 226 sowie 15 zusätzliche für den wärmeren Zweig. Zeitüberschreitungen wurden ab dem letzten vollständigen Aufruf wiederholt. Abgebrochene Versuche und Diagnoseaufrufe sind in diesen Summen ausgeschlossen. Die Laufzeiten unter konkurrierender CPU-Last eignen sich nicht für einen Geschwindigkeitsvergleich.

Die Eingaben wurden beim Wiederabspielen anhand ihrer Hashes und Slotzuordnung geprüft. Lean prüfte den Abhängigkeitsgraphen. Die deutschen Antworten und das vollständige Originalprojekt erhielten keine formale Bestätigung. Weder die [Domänenadapter](lean-overlays.md) noch der separate 0,6B-Prüfer waren im Härtetest aktiv. Der Vergleich misst die neue Rollensteuerung einschließlich geänderter Anweisungen. Eine Verbesserung durch LoRA ist damit offen.

## Separates Prüfertraining

Qwen3-0.6B lernte mit 48 synthetischen Beispielen und 12 Validierungsfällen. Bei 36 zurückgehaltenen Textvergleichen blieb die Trefferzahl bei 13. Sechs Fehler verschwanden und sechs neue kamen hinzu. Falsche Ablehnungen stiegen von 4 auf 6. Falsche Annahmen bei widersprüchlichem Text sanken von 8 auf 5, bei fehlendem Text von 6 auf 5. Der [Trainingsbericht](lean-verdict-lora.json) dokumentiert die verfehlte Freigabe. Der Adapter bleibt deaktiviert.

## Kontrollaufgaben zum Textabgleich

Jede Rolle erhielt dieselben 36 Fälle in zufälliger Reihenfolge, darunter je zwölf übereinstimmende, abweichende und fehlende Quelltexte. Temperatur null, ein Ausgabetoken. Die Aufrufe sind in den 203 Aufrufen des Härtetests nicht enthalten.

| Modell und Rolle | Richtig / 36 | Richtige abgelehnt / 12 | Widerspruch akzeptiert / 12 | Fehlenden Beleg akzeptiert / 12 | Korrekt enthalten / 12 |
|---|---:|---:|---:|---:|---:|
| [Qwen-1,7B](lean-controls-qwen.json) Kritiker | 20 | 1 | 9 | 2 | 6 |
| Qwen-1,7B Prüfer | 19 | 0 | 11 | 4 | 6 |
| [Dory](lean-controls-dory.json) Kritiker | 29 | 7 | 0 | 0 | 12 |
| Dory Prüfer | 30 | 6 | 0 | 0 | 12 |

Bei wörtlicher Übereinstimmung stimmte der Qwen-Prüfer immer zu. Er akzeptierte auch elf von zwölf widersprüchlichen Texten. Der Dory-Prüfer ließ keinen Widerspruch durch, verwarf aber die Hälfte der richtigen Beispiele. Bei dieser klar definierten Aufgabe kann ein deterministischer Textvergleich beide Fehlerarten vermeiden. Diese Ergebnisse lassen sich nicht auf mathematisch gleichwertige Umformulierungen übertragen.
