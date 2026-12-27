# Wie gut erklären die kleinen Modelle den Lean-Quelltext?

Die [200 Lernkarten](lean-cards.json) enthalten eigene deutsche Erklärungen, Kontrollfragen, Antworten und Verweise auf die Originalzeilen. Je 50 Karten behandeln Schlussbeweis, Analysis, Arithmetik und Konstruktion. Die [12 Einstiegslektionen](lean-lessons.md) behandeln elf weitere Sätze und eine Definition.

## Was Lean geprüft hat

Lean 4.19 prüft je Karte einen kleinen Schluss oder ein Zahlenbeispiel. Die [Prüfliste](lean-card-checks.json) dokumentiert die von Lean gemeldeten Axiome. Die deutsche Erklärung, die Übertragung vom Beispiel auf den Satz und der vollständige Beweis bleiben separat zu prüfen. Die Pfade ab Main.lean beruhen auf statischen Referenzen.

## Was trainiert wurde

Je Modell gibt es vier getrennte Ausgabeköpfe, jeweils ausgehend vom gewählten Stand der zwölf Lektionen. Der erste Block verwendet 25 Erklärungen, der zweite alle 50. Je Block werden 30 Adam-Schritte mit Rang 8 berechnet. Die fünf Validierungsfragen je Gebiet wählen die Epoche und den Stand. Fünf andere Fragen dienen als Test. Die zugehörigen Satzideen kommen im Training vor.

Der Python-Code wendet die NPZ-Gewichte auf die Ausgabelogits an. Die GGUF-Datei bleibt unverändert. Die Dateien funktionieren nur mit passenden Modellgewichten und sind inkompatibel mit dem Schalter `--lora` von llama.cpp. Für jede Vorhersage geht das korrekte bisherige Antwortstück ein. Die Trefferquote beschreibt das nächste Token. Ein Test frei formulierter Erklärungen oder des Verständnisses durch Schüler steht aus.

[Hardware und Modelle](lean-modelle.md) · [Zeitmessung je Block und Modell](lean-card-timings.json)

## Nachvollziehen

Aus dem Projektverzeichnis mit dem Quellordner grh-compact/src der verlinkten Revision und Lean im Suchpfad ausführen.

```sh
python scripts/lean_card_check.py --repo "$SRC" --lean --output "$NEW_DIR"
python scripts/lean_card_benchmark.py sources "$SRC"
```

Für die Modellmessung werden zusätzlich NumPy, SciPy, gguf und ein lokaler llama-server mit `--embedding --pooling none` benötigt. Die privaten Elternstände stammen aus dem Lernpaket. Beispiel für den ersten Zweig mit Qwen3 1,7B und Port 19318.

```sh
python scripts/lean_lesson_states.py "$NEW_DIR/data260.jsonl" 19318 "$GGUF" "$NEW_DIR/qwen-states260.npz"
python scripts/lean_lesson_head.py "$GGUF" "$NEW_DIR/qwen-states260.npz" "$NEW_DIR/qwen-head260" "$NEW_DIR/qwen-schoolhead25/lesson-1.npz"
# Nach dem gleichen Ablauf für alle vier Zweige
python scripts/lean_card_benchmark.py qwen "$GGUF" --work "$NEW_DIR"
```

Dory nutzt den zweiten Elternstand, zwei Schleifen und last_loop. Die Wiederholungsmessung liest die gespeicherten Zustände, prüft Dateihashes und berechnet die Testwerte mit dem vollständigen Vokabular erneut.

## Gemessene Zeiten und Ergebnisse

| Modell | Modellzustände | Training mit Validierung und Test | Erneute Testrechnung | Treffer vorher | Treffer danach |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen3 1,7B | 180,3 s | 113,3 s | 35,8 s | 142/277 | 143/277 |
| Dory 2.0 4B | 433,2 s | 132,2 s | 57,0 s | 119/238 | 119/238 |

Das Erstellen der Karten dauerte rund 184 Sekunden, das Zeitfenster von der ersten Zustandserfassung bis zum letzten Training 642 Sekunden. Einschließlich der erneuten Auswertung vergingen ab der Kartenaufteilung 833 Sekunden. Dateizeiten erlauben eine rückblickende Näherung inklusive Wartezeiten und einem Dory-Neustart. Die Phasen überlappten. Die Nachrechnung mit gespeicherten Zuständen, der Quellenabgleich (3,8 s) und Lean (12,4 s) wurden separat mit einer monotonen Uhr gemessen. Die Hashprüfung der Modelle kam zur Nachrechnung hinzu.

Vor dem Training traf Qwen bei einer von 20 Testantworten alle Tokens, danach bei keiner. Bei Dory gelang es in beiden Fällen keinmal. Die Modelle zerlegen Antworten unterschiedlich. Es gibt keinen belastbaren Nachweis einer Verbesserung.
