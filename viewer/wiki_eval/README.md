# Wikipedia im Lean-Härtetest

## Zwölf freie Antworten

Gleiche fünf Lean-Karten je Frage, gleiche Fragen und Systemanweisung, Qwen3 1,7B Q4_K_M ohne Adapter, llama.cpp b13727, vier parallele Slots, vier CPU-Threads, Kontext 8192 insgesamt, KV q8_0, greedy, Seed 42. Nur der Wikipedia-Abschnitt ändert sich. Die Suchbegriffe wurden anhand dieser Fragen verbessert. Das ist ein Entwicklungstest. Ein einzelner KI-Prüfer sah die Antworten gemischt ohne Kennzeichnung der Variante. Wikipedia-Verweise können die Variante erkennen lassen. Keine formale Verifikation.

| Kontext | Kernschluss K | Detail D | Beleg B | Verlässlichkeit V | Gesamt | Median je Anfrage |
|---|---:|---:|---:|---:|---:|---:|
| Lean | 1 | 8 | 3 | 1 | 13/48 | 54,64 s |
| Lean und Wikipedia | 0 | 9 | 1 | 0 | 10/48 | 54,33 s |

Je ein Punkt pro Kriterium und Frage. Siehe grades.json mit Gründen, baseline.jsonl und graphrag.jsonl. Mehr Hintergrund verbessert hier den Beweisschritt nicht. Wikipedia deshalb optional zuschalten. Die Trainingsmetriken messen separat die Vorhersage des nächsten Tokens mit vorgegebenem korrektem Präfix.

Ab viewer mit installierten npm-Abhängigkeiten und laufendem llama-server auf Port 18759 reproduzieren. replay.py prüft Karten-IDs und Systemanweisung gegen den Lean-Benchmark. Quellen und Versionslinks stehen in hits.json und ../wiki_data/seed. Wikipedia-Auszüge und Bearbeitungen unter [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), Autorinnen und Autoren in der Versionsgeschichte.

```sh
cd wiki_eval
node retrieve.mjs > /tmp/hits.json
cmp hits.json /tmp/hits.json
python replay.py 18759 > /tmp/base.jsonl
python replay.py 18759 hits.json > /tmp/wiki.jsonl
```

## Browser

Ab viewer `node wiki_eval/browser.mjs`, dann dist/benchmark.html in Chromium öffnen oder `python wiki_eval/local.py MODELL.gguf base ADAPTER.gguf` mit Playwright aufrufen. Adapter aus wiki_train vorher entpacken. Eine kurze Frage pro Rolle, Fälle 1, 12 und 9. Maximal 64 Ausgabetokens, abgeschnittene Antworten möglich. Setup pro geladener Datei in Sekunden, chunks zählt nichtleere Ausgabeabschnitte. Browser und Zwölferlauf haben unterschiedliche Prompts. Die drei Stichproben erlauben keine allgemeine Rangfolge.

Für den Betreiber auf webrtc.ananta.de die Seite mit derselben Sitzung und einer passenden CSP für die kompilierten Skripte bereitstellen. Anbieteraufrufe laufen nur nach Auswahl und Start, je drei Anfragen mit öffentlichen Texten. Der Browser übermittelt keine eigenen Anbieterschlüssel. DeepSeek direkt und OpenRouter verwenden die Gateway-Modelle aus app/remote.ts. Temperatur wird extern vom Anbieter bestimmt. Keine automatischen Wiederholungen. Vorab Budget im Gateway begrenzen. Keine Messwerte für unbestätigte Anbieteraufrufe.

## Rechteprüfung

Getestet gegen [Gateway ac22324](https://github.com/ananta888/codecompass/tree/ac223242575c9975c33dab7674c7ff843d7f4d04/deploy/meet_gateway). Mit Python 3.11+ `python wiki_eval/access_check.py /pfad/zu/deploy/meet_gateway`. Drei Tests mit Testkonten im Speicher, temporärer Datenbank und simuliertem Anbieter. Die Tests beschreiben den vorgefundenen Stand und müssen bei einer Härtung mit angepasst werden.

| Pfad unter /codecompass/api | Befund |
|---|---|
| GET health, auth/session | Öffentlich, Status enthält zusätzlich Konfigurationsmerkmale. Öffentliche Bereitschaftsanzeige auf das Nötigste reduzieren. |
| GET auth/login, auth/callback | Öffentlicher Einstieg mit State und PKCE. POST auth/logout prüft Origin und entfernt die lokale Sitzung. |
| GET und POST profile | Eigene Daten je Nutzer und Datensatz bei festem Issuer. Auch angemeldete Gäste können schreiben. Getrennte Freigabe prüfen. |
| POST chat/completions, decision, audio/speech | Origin, Sitzung und dieselbe Rollengruppe user, teacher, premium oder admin. Fehlende API-Rolle kann per Voreinstellung zu user werden. |
| GET admin, GET und POST admin/config, GET admin/usage | admin erforderlich. Konfigurationsänderung zusätzlich mit Origin-Prüfung. Leserechte für Kosten und Änderungsrechte trennen. |

Vor produktiver Freigabe explizite Rechte provisionieren und effektives authenticated_default_user auf false setzen. Laufende Konfiguration, Client-Rollenzuordnung, Gruppen, Widerruf, Audit und Proxy separat prüfen. Eigene Schlüssel im Browser umgehen absichtlich das Gateway. Dies ist keine Freigabe des Live-Systems.

### Beobachtungen aus Chromium

In browser.jsonl stehen zwölf echte Antworten. Median der drei Antwortzeiten ohne Einrichten, jeweils Basis und Rollenadapter, für 0,6B 16,22 und 16,06 Sekunden, für 1,7B 40,30 und 41,16 Sekunden. Gemeinsamer Cloud-Rechner, keine Messung auf einem Fairphone.

Bei 1,7B nennen beide Ananta-Läufe den richtigen Beweisterm. Beide Infinity-Läufe erkennen die Dreiecksungleichung und brechen beim Ausführen ab. Luna erklärt die geforderte Ausnahme in keinem Lauf überzeugend. Bei 0,6B erzeugen zwei Adapter deutliche Wiederholungen. Für einen Standardwechsel reichen diese Ergebnisse nicht aus.

## Optionaler Gastversuch für den Betreiber

guest-trial.patch ist ein geprüfter Entwurf für den oben genannten separaten Gateway-Branch. Er ist nicht aktiv. Nach `git apply --check viewer/wiki_eval/guest-trial.patch` im passenden Checkout anwenden und die Rechteprüfung wiederholen. Zwei zusätzliche Testgruppen prüfen den Patch. Vor dem Einschalten die vorhandene Konfiguration auf explizite Rollen und authenticated_default_user=false umstellen. Persistierte Altwerte haben Vorrang. Unbekannte Rollen werden dann als guest behandelt. Erst die vom Betreiber angelegte Datei guest-trial.enabled im privaten DATA-Verzeichnis öffnet den Versuch. Entfernen stoppt neue Gastanfragen.

Für alle angemeldeten Teilnehmer einschließlich Betreiber und Admin gelten pro UTC-Tag und Konto höchstens 20 Gateway-Anfragen und 0,20 USD reserviertes Budget über alle Anbieter zusammen. Das erste erreichte Limit zählt. Der Schutz greift auch bei höheren Admin-Einstellungen. Strengere bestehende Limits bleiben wirksam. Eine Trio-Runde kann drei Anfragen verbrauchen. Eigene Schlüssel und lokale Modelle fallen außerhalb der Abrechnung.

Bei einem Update bestehende Werte ausdrücklich prüfen. Für 20 vollständige Chat-Anfragen bis 10.000 Eingabebytes sind user_requests=20, user_daily_microusd=200000 und user_chars=200000 sinnvoll. Die bisherigen 6000 Bytes können bereits nach ein bis zwei Anfragen aufgebraucht sein. Gruppen- und Gesamtgrenzen sowie bestehende Überschreibungen können früher greifen. Die Sammelgruppe all-authenticated hat standardmäßig 0,30 USD pro Tag. Ohne gesonderte Freigabe keine gemeinsamen Limits erhöhen. Die Obergrenze ist kein garantiertes Guthaben. Reservierungen zählen auch bei Anbieterfehlern. Keine Freigabe für anonyme Nutzer, JEV, Audio oder Administration. Das Testbudget für Vergleichsläufe wird nicht auf Gäste übertragen.

## Meet als mögliche Erweiterung

Im [Ananta-Datenkanal](https://github.com/ananta888/ananta/blob/b2d161fd44de500b3c14203bfefb0247cd2bc831/frontend-angular/src/app/services/webrtc-public-media-extension.ts) nur Verfügbarkeit bekanntgeben. Erst nach beidseitiger Freigabe einzelne öffentliche Aufgaben direkt an ein Gerät schicken. Ananta erklärt, Infinity entwickelt ein Beispiel und Luna prüft unabhängig. Modelle und Adapter bleiben lokal. Keine Schlüssel, Profile, privaten Chats oder ausführbaren Aufträge senden. Rollen und Raumzugehörigkeit serverseitig prüfen, Beiträge als ungeprüft markieren. Bei Widerruf, Verlassen, leerem Akku oder Zeitüberschreitung abbrechen. Keine automatische Cloud-Ersatzanfrage. Das ist ein Entwurf, keine aktivierte Rechenfreigabe.
