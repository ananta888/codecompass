# Modelle und Agenten für den Lean-Versuch

[Alle 171 Adapter als Tabelle](lean-adapter.csv) · [Ladeanleitung](lean-overlays.md) · [Härtetest](lean-review-results.md)

Jede Zeile der CSV nennt die konkrete Adapterdatei, ihre Prüfsumme und den vorgesehenen Einsatz. Der Härtetest lief mit den Basismodellen. Für die 170 GGUF-Adapter unterscheidet sich das Trainingsfenster je Rolle. Sie lernen lokale Zusammenhänge zwischen Tokens. Ein Gewinn bei den Rollenaufgaben ist noch offen.

| Modell | Agent | LoRA | Rolle | Domäne |
|---|---|---:|---|---|
| Qwen3-1.7B Q4_K_M | Planer | 17 × Rang 4 | Beweis gliedern | 8 + Gesamtvergleich |
| Qwen3-1.7B Q4_K_M | Ersteller | 17 × Rang 4 | Erklärung schreiben oder überarbeiten | 8 + Gesamtvergleich |
| Qwen3-1.7B Q4_K_M | Kritiker | 17 × Rang 4 | Lücken und Widersprüche suchen | 8 + Gesamtvergleich |
| Qwen3-1.7B Q4_K_M | Prüfer | 17 × Rang 4 | Quellenbelege beurteilen | 8 + Gesamtvergleich |
| Qwen3-1.7B Q4_K_M | Finalisierer | 17 × Rang 4 | Antwort auswählen oder sich enthalten | 8 + Gesamtvergleich |
| Nemotron Labs Dory 2.0-4B DMix Q4_K_M | Planer | 17 × Rang 4 | Beweis gliedern | 8 + Gesamtvergleich |
| Nemotron Labs Dory 2.0-4B DMix Q4_K_M | Ersteller | 17 × Rang 4 | Erklärung schreiben oder überarbeiten | 8 + Gesamtvergleich |
| Nemotron Labs Dory 2.0-4B DMix Q4_K_M | Kritiker | 17 × Rang 4 | Lücken und Widersprüche suchen | 8 + Gesamtvergleich |
| Nemotron Labs Dory 2.0-4B DMix Q4_K_M | Prüfer | 17 × Rang 4 | Quellenbelege beurteilen | 8 + Gesamtvergleich |
| Nemotron Labs Dory 2.0-4B DMix Q4_K_M | Finalisierer | 17 × Rang 4 | Antwort auswählen oder sich enthalten | 8 + Gesamtvergleich |
| Qwen3-0.6B BF16 | Separater Prüfer | 1 × Rang 8 | Textvergleich | Domänenübergreifend |
| Multilingual MiniLM-L12-v2 | Suche | 0 | 384-dimensionale Vektoren | Sprachübergreifend |
| TinyStories VQ-VAE | NCM | 0 | Felder nach Relevanz ordnen | Domänenübergreifend |

Der Planer lief in diesem Versuch immer mit Qwen3-1.7B. Für Dory gibt es ebenfalls einen Planer-Adapter. Der separate Prüfer lernte an 48 synthetischen Beispielen. Von 60 Trainingsschritten gewann Schritt 58 auf der Validierungsmenge. Der [Kontrolltest](lean-verdict-lora.json) ergab mehr fälschlich abgelehnte richtige Aussagen. Dieser Adapter bleibt privat und deaktiviert. RLM steuert die Abfragen. Lean prüft formale Aussagen.

## Aufteilung der 794 Lean-Dateien

| Domäne | ID | Etappe 1 | Etappe 2 insgesamt | Adapter beider Modelle |
|---|---|---:|---:|---:|
| Analysis und Weil-Theorie | `analytic` | 48 | 96 | 20 |
| Arithmetik und Klassenkörpertheorie | `arithmetic` | 64 | 127 | 20 |
| Allgemeine Algebra | `algebra` | 41 | 82 | 20 |
| Geometrie und Kohomologie | `geometry` | 56 | 111 | 20 |
| Darstellungstheorie | `representations` | 52 | 104 | 20 |
| Lokale und p-adische Theorie | `local` | 42 | 84 | 20 |
| Beweiskonstruktion | `construction` | 63 | 125 | 20 |
| Schlussbeweis und Hauptsätze | `final` | 33 | 65 | 20 |

Die Etappen bauen innerhalb jeder Domäne aufeinander auf. Die zehn Adapter für den gesamten Korpus sind eigene Vergleichswerte. Die Zuordnung folgt den [Quellpfaden](../scripts/lean_domains.py).

## RAM und Kontext

| Modell | Datei in GiB | RAM in GiB¹ | Kontext im Versuch | Größter Aufruf² | Natives Fenster bzw. Feldlimit | Eingabe Tok./s | Ausgabe Tok./s |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B) BF16 | 1,40 | 1,65 | 2.048 | separat | 32.768 | 236 | 8,0 |
| [Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B) Q4_K_M | 1,03 | 1,91 | 3.072 pro Slot | 1.512 | 32.768 | 133 | 15,2 |
| [Dory 2.0-4B](https://huggingface.co/nvidia/NVIDIA-Nemotron-Labs-Dory2.0-4B-BF16) DMix Q4_K_M | 2,50 | 2,92 | 2.048 pro Slot | 1.493 | 262.144 | 28 | 4,2 |
| [MiniLM](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) ONNX | 0,11 | 0,53 | 128 | separat | 128 | 4.611 | – |
| [NCM TinyStories](https://huggingface.co/hazyresearch/ncm-checkpoints) VQ-VAE | 0,21 | 0,57 | 128 | separat | 128 | 2.018 | – |

¹ CPU-Lauf in der Cloud. Bei den beiden GGUF-Modellen gibt llama.cpp die Puffer für Gewichte, Kontext und Berechnung über alle fünf getrennten Slots zusammen an. Die Gewichtsdaten werden geteilt. Bei den übrigen Modellen ist der Wert der gemessene Höchststand des einzelnen Python-Prozesses einschließlich Bibliotheken. Für den 0,6B-Prüfer wurden die Gewichte explizit in den RAM kopiert und 2.048 Tokens ohne KV-Cache verarbeitet. Für MiniLM und NCM wurde je ein kurzer Text verwendet. Die Messmethoden unterscheiden sich. Dateizugriffe über Memory Mapping können den tatsächlich residenten Anteil verändern. Diese Zahlen sind keine Trainingsspitzen oder garantierten Systemanforderungen.

² Tokens einschließlich Antwort über alle drei Varianten. Die maximale Länge wurde nicht ausgereizt. Beide Qwen-Konfigurationen geben technisch 40.960 Positionen an. Die Modellkarten nennen 32.768 Kontexttokens. Für die Textencoder gilt das Feldlimit der verwendeten Pipeline. MiniLM gibt je Text 384 Zahlen aus.

### Mehr Kontext einplanen

- Qwen-1,7B nutzt 892,5 MiB Q8-KV für 5 × 3.072 Tokens. Weitere 1.024 Tokens je Slot kosten über alle fünf Slots rund 297,5 MiB.
- Dory nutzt bei zwei internen Schleifen und `last_loop` 240 MiB F16-KV plus 149,41 MiB rekurrenten Zustand für 5 × 2.048 Tokens. Weitere 1.024 Tokens je Slot kosten über alle fünf Slots rund 120 MiB.
- Bei voller nativer Länge ergäben sich rechnerisch rund 1,86 GiB KV für einen Qwen-Slot und 6 GiB KV für einen Dory-Slot. Hinzu kommen Modell, Arbeitsbereiche und Laufzeit. Dies ist eine Hochrechnung ohne Langkontexttest.

### Adapterprüfung

Alle 170 GGUF-Adapter wurden mit ihrem Basismodell geladen und einzeln bei deaktivierten übrigen Adaptern angesteuert. Alle 170 Testaufrufe meldeten die richtige Adapter-ID und den richtigen Slot und beantworteten die einfache Rechenfrage korrekt. Das ist ein Funktionstest der Zuordnung. Der Einfluss auf die Qualität der Lean-Antworten wurde dabei nicht gemessen.

Beim längeren Geschwindigkeitstest stieg der Spitzenwert für Qwen-0,6B auf 2,22 GiB und beim Kodieren von 128 Tokens für NCM auf 0,62 GiB. Ein einzelner Kontrollvergleich mit 159 Eingabetokens und einer Entscheidung aus drei Klassen dauerte beim 0,6B-Basismodell im Median 0,59 Sekunden über fünf Wiederholungen. Die Messung schließt die Tokenisierung aus. Die LoRA-Gewichte waren deaktiviert. Die verschiedenen Runner und Zahlenformate beeinflussen den Vergleich deutlich.

## Hardware und Software am 27. Dezember 2026

Die Messungen stammen aus der Codex-Cloud. Weder das Fairphone noch die lokale RTX 5060 Ti waren beteiligt.

| Komponente | Sichtbar oder verwendet |
|---|---|
| CPU | AMD EPYC 9V74 80-Core Processor, x86-64. Der Prozess konnte 9 logische CPUs nutzen (0–8). Die Modellbezeichnung ist keine Reservierung von 80 Kernen. |
| CPU-Funktionen | AVX2, FMA, AVX-512, VNNI und BF16 sichtbar |
| Speicher | 10.206.448 KiB laut Betriebssystem, rund 9,73 GiB. Kein Swap. |
| Beschleuniger | CPU-Betrieb. Keine sichtbaren NVIDIA- oder DRM-Geräte. |
| System | Debian GNU/Linux 13, Linux 6.18.64, Python 3.12.16 |
| Qwen-Runner | llama.cpp 1.2.0-dev, Build 13727, Commit cda1baf93, GNU 11.4.0 |
| Dory-Runner | llama.cpp 1.1.0-dev, Commit c7a2009584dce855eb7dece379010e89f1ceb521, Clang 19.1.7 |
| Prüfertraining | PyTorch 2.7.1+cpu, Transformers 4.57.6, PEFT 0.17.1, Safetensors 0.8.0, Tokenizers 0.22.1 |
| Encoder und lexikalische Anpassung | ONNX Runtime 1.23.2, NumPy 2.3.5 und SciPy 1.17.0 für die GGUF-Anpassung |
| Belegprüfung | Lean 4.19.0, Commit 6caaee842e94, [Umfang der formalen Kontrollen](lean-family-holdout.md) |

Die physische RAM-Bandbreite, die Taktfrequenz unter Last, die dauerhafte CPU-Zuteilung und andere Last auf dem Host sind unbekannt. Die Messwerte lassen sich daher nur unter ähnlichen Bedingungen vergleichen.

Im Härtetest verwenden die Server fünf getrennte Slots, Flash Attention, 512 Tokens pro Batch und 128 pro Microbatch. Für Qwens erste Runde und Dory waren 6 Threads für die Ausgabe und 7 für die Eingabe konfiguriert. Qwens Rückkehr lief mit zwei Threads. Mehrere Aufgaben teilten sich die CPU. Nach Zeitüberschreitungen wurden einzelne Aufrufe wiederholt. Die exakten Modellstände stehen in der [Runner-Dokumentation](lean-dory.md) und im [Prüferprotokoll](lean-verdict-lora.json).

## Geschwindigkeit mit zwei CPU-Threads

[Messwerte der Einzelversuche](lean-speed.json). Für die Textausgabe zählen nur die Schritte nach dem ersten Token. Der erste Schritt verarbeitet die Eingabe. Die Zahlen beziehen sich auf einen aktiven Aufruf ohne LoRA. Es gab pro Modell einen Aufwärmlauf und danach drei Messungen mit je 128 Eingabetokens und 32 weiteren Ausgabeschritten. Gemeldet wird der Median. Qwen-1,7B und Dory liefen mit dem jeweiligen llama.cpp-Server, fünf reservierten Slots, zwei Threads für beide Phasen, deaktivierter Prompt-Wiederverwendung, Temperatur null und deaktiviertem vorzeitigem Ende. Bei ihnen liefern die internen Timings die Verarbeitungszeit. Qwen-0,6B verwendete das BF16-Basismodell in Transformers mit Greedy-Decoding und KV-Cache. Zeiten wurden mit einer monotonen Uhr erfasst. Der Verifikationslauf ohne KV-Cache ist eine eigene Messung.

Der Testtext war die zwanzigfache Wiederholung von „Für alle natürlichen Zahlen gilt die folgende Aussage über Primzahlen und Nullstellen der Zetafunktion. “, gekürzt auf die ersten 128 Tokens des jeweiligen Tokenizers. Gleiche Tokenzahl ergibt je nach Vokabular unterschiedliche Textlängen. MiniLM und NCM erhielten elf Messungen nach dem Aufwärmen. MiniLM beinhaltet die Tokenisierung und das Pooling. Bei NCM wurde das bereits tokenisierte Feld kodiert. Beide erzeugen keine Antworttokens. Die Eingaberaten sind daher nur innerhalb des angegebenen Arbeitsablaufs aussagekräftig.
