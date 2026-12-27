# Sechs experimentelle Wikipedia-LoRAs

Dieses kleine Experiment prüft deutsche Antwortmuster mit expliziten Quellen. Ananta benennt den Wikipedia-Begriff und zitiert einen Satz aus der Lernkarte. Infinity erklärt ihn an einem ausgearbeiteten Beispiel. Luna beantwortet die Kontrollfrage und grenzt Hintergrundwissen von Beweisgründen ab. Die Rollen werden separat für Qwen3 0,6B und Qwen3 1,7B trainiert. Jeder Adapter ist unabhängig, ohne Elternadapter.

Die 19 Karten stammen aus [lean-cards.json](../../docs/lean-cards.json). Die Verknüpfungen zu 18 deutschsprachigen Artikeln sind für diesen Versuch fest vorgegeben. Die Artikel liefern einen kurzen Ausschnitt als Kontext. Jeder Beispieldatensatz vermerkt Kartenschlüssel, Artikel, Revision, Link und Ausschnitt-Prüfsumme. Die Rollen nutzen je zwölf Trainingsfälle in zwei kumulativen Blöcken, drei Validierungsfälle und vier Testfälle. Kein Lean-Dateipfad, Wikipedia-Titel, Ausschnitt oder Revisionsschlüssel überschneidet sich zwischen den vier Teilmengen. Für neue Themen müssen passende Lernkarten, geprüfte Beispiele und die Aufteilung in `pilot.py` ergänzt werden. Es werden keine Chatprotokolle der Besucher verwendet.

## Reproduktion

Vom Repository-Stamm aus, mit Python 3.12, NumPy 2.3.5, SciPy 1.17.0, Bash und curl. Im Versuch kamen llama.cpp b13727 (cda1baf93) und das gguf-py-Verzeichnis des vorhandenen Dory-Forks bei c7a2009584dce855eb7dece379010e89f1ceb521 zum Einsatz. Die [Modelllinks](../app/chat.ts) und [SHA-256-Werte](../app/runner.ts) sind festgelegt. Die beiden Ausgabeverzeichnisse dürfen noch nicht existieren.

```bash
python -m unittest viewer.wiki_train.test_pilot
export PYTHONPATH=/pfad/zu/llama.cpp/gguf-py
bash viewer/wiki_train/run.sh /pfad/zu/llama-server /modelle/Qwen3-0.6B-Q4_K_M.gguf viewer/wiki_data/seed /tmp/train-mini
bash viewer/wiki_train/run.sh /pfad/zu/llama-server /modelle/Qwen3-1.7B-Q4_K_M.gguf viewer/wiki_data/seed /tmp/train-standard
```

Alternativ zum Ordner mit den vorbereiteten Artikeln kann das dritte Argument eine JSONL-Datei mit den Feldern `title`, `revision` und `text` sein. Jede erforderliche Seite muss eindeutig sein. Die Regressionstests vergleichen die Hashes der für den Lauf verwendeten Eingaben und entpackten Adapter mit den hinterlegten Berichten. Eine Änderung der Artikelrevisionen erfordert neue Berichte und erneute Auswertung.

Der lokale Prozess für die Merkmalsberechnung läuft ausschließlich während des Trainings auf 127.0.0.1. Port 19349 lässt sich über CC_TRAIN_PORT ändern. Die Berechnung braucht keine GPU. Für die spätere Nutzung im Browser reichen das jeweilige Basis-GGUF und ein einziger passender Adapter. Die im Repository hinterlegten GGUF-Dateien sind mit gzip komprimiert. Bei manueller Verwendung zuerst entpacken.

## Auswertung

Das Basismodell bleibt eingefroren. Trainiert wird eine Rang-8-Korrektur der Ausgabeprojektion für die im Training beobachteten Zieltoken. Die Normalisierung umfasst das vollständige Vokabular. Der Trainer wählt Epochen und den exportierten der zwei trainierten Stände anhand der Validierungs-NLL. Die Felder `selected` und `exported` erlauben getrennte Entscheidungen mit und ohne Berücksichtigung der Basis. Die Schichten für Aufmerksamkeit und Abruf bleiben unverändert.

Beim Test erhält das Modell jeweils das richtige bisherige Antwortpräfix. Top-1 zählt zutreffende nächste Token, die NLL misst den mittleren negativen natürlichen Logarithmus der Wahrscheinlichkeit des wahren nächsten Tokens. Niedrigere NLL ist besser. Die Antworten enthalten wiederkehrende Quellenformeln und teils direkte Übernahmen aus dem Prompt. Die Resultate belegen keine allgemeine Verbesserung frei formulierter Erklärungen, der Suchqualität oder der mathematischen Korrektheit. Die Testfälle sind Spiegelung, Monom, Polynom und Euler-Produkt. Das gesonderte [Lean-Replay](../wiki_eval/) prüft andere Aufgaben.

## Messergebnisse des Pilotlaufs

Je Rolle vier zurückgehaltene Fälle. Die Spalten enthalten Top-1-Treffer pro Zieltoken und NLL, jeweils ohne und mit dem auf der Validierungsmenge gewählten Adapter.

| Modell | Rolle | Top-1 Basis | Top-1 LoRA | NLL Basis | NLL LoRA |
|---|---|---:|---:|---:|---:|
| 0,6B | Ananta | 134/190 | 172/190 | 1,796 | 0,467 |
| 0,6B | Infinity | 114/209 | 117/209 | 2,260 | 2,045 |
| 0,6B | Luna | 71/156 | 91/156 | 3,187 | 2,069 |
| 1,7B | Ananta | 130/190 | 173/190 | 1,692 | 0,425 |
| 1,7B | Infinity | 124/209 | 127/209 | 1,995 | 1,584 |
| 1,7B | Luna | 65/156 | 118/156 | 3,191 | 1,444 |

Das Training inklusive Merkmalsextraktion und Export lief auf einer Cloud-CPU mit vier Threads. Die Laufzeit für 1,7B setzt sich aus zwei Läufen zusammen, da das System den Modellserver vor der dritten Rolle bei Speicherknappheit stoppte. Luna wurde separat mit identischen Eingaben und Einstellungen trainiert. Beide [Berichte für 0,6B](report-mini.json) und [1,7B](report.json) enthalten Einzelwerte, Quellrevisionen und Prüfsummen.

## Quellen

- Wikipedia-Autorinnen und -Autoren, deutsche Wikipedia, gekürzte und aufbereitete Auszüge aus dem [Startbestand](../wiki_data/seed/), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Die genauen Versionslinks sind jeweils im Feld `sources` des Berichts angegeben.
- Lean-Lernkarten aus CodeCompass mit Verweisen auf lsernau/grh-lean, Revision 72fead102f663d5c7a407964a13dc0cf9d977207.
- Qwen Team, Qwen3, Apache-2.0. Die Adapter enthalten keine vollständigen Modellgewichte.
