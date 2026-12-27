# CodeCompass · Projektkarte

Die eigenständige Angular-App erzeugt eine einzelne HTML-Datei. Sie liest Daten aus dem CodeCompass-Index, aus einem Domain-Graph oder aus einer JSON-Datei nach dem Muster [example.json](example.json). Zum Ansehen reicht ein moderner Browser. Ohne WebGL 2 verwendet die 3D-Ansicht eine vereinfachte Canvas-Projektion.

## Eigene Karte erstellen

Im Projektstamm mit Python 3.11+, Node 24 und npm ausführen.

```sh
python -m codecompass_slice index --repo examples/polyglot --index /tmp/orders.json
cd viewer
npm ci
node check.mjs
npm run build -- /tmp/orders.json
```

Danach `dist/index.html` lokal öffnen. Ohne Dateinamen baut npm das Demoprojekt. Über **JSON öffnen** lässt sich das Projekt jederzeit wechseln. Eingebettete Dateien teilen den Inhalt des Index mit allen Empfängern. Vor einer Veröffentlichung sensible Daten entfernen.

- **Domänen** gruppiert die Knoten nach domain_id bzw. dem ersten Pfadsegment. Kanten zwischen Gruppen zählen die statischen Verbindungen. Über **Gebiet wählen** springt man direkt in eine Gruppe.
- **Ansicht · Layout · Filter** enthält Liste, 2D, 3D, Kraft, Hierarchie, Radiallayout, Typenfilter und Nachbarschaftstiefe. Das kleine Radiallayout verteilt bis zu 16 Knoten auf einem räumlichen Ring. Gespeicherte visuelle Profile bleiben im lokalen Browser, sofern dieser Speicherung zulässt.
- **Vernetzung** färbt den Knotengrad mit Kantengewichten von Violett bis Gelb. Der höchste Wert bezieht sich auf den aktuellen Ausschnitt. Die Auswahl wird gesondert hervorgehoben. Die normale Färbung folgt dem Profil.
- **Verknüpfungen** zeigt eingehende und ausgehende Kanten aus dem vollständigen Index. Die Anzeige lässt sich filtern. Gestrichelte Pfeile zeigen statische Referenzen. Durchgezogene Linien stehen unter anderem für die Zugehörigkeit zu einer Datei. Bei mehr als 2.000 Kanten werden Pfeile und Strichelung für eine kompakte Übersicht ausgeblendet. Für Details die Umgebung öffnen.
- **Zeta-Fläche** berechnet den Betrag der Riemannschen Zetafunktion mit Euler–Maclaurin im Fenster 0 ≤ σ ≤ 1 und 10 ≤ t ≤ 28. Betrag und Farbe zeigen dieselbe Größe. Weiß folgt der kritischen Linie. Per Klick, Regler oder Markierung wird ein Zahlenwert berechnet. Die Markierungen sind Näherungen. Die räumliche Lage des Codegraphen hat keine mathematische Bedeutung.

## Lean und lokaler Chat

Für die Lean-Karte erwartet das Hilfsskript den [kompakten Quellstand](../docs/lean-complete.md), einen CodeCompass-Index als lean-index.json darin und den HTML-Lernkartenexport. Es verknüpft Karten über exakte Symbolschlüssel. Der geführte Weg erscheint nur, wenn der Graph alle vier verwendeten Referenzen enthält. Es ist eine kurze Auswahl aus dem statischen Graphen. Ein Beweis im Lean-Kernel und die Prüfung einer Modellantwort sind getrennte Aufgaben.

```sh
python lean_example.py "$COMPACT" Lean-7088-Lernkarten.html /tmp/map.json
python export_head.py "$QWEN" "$HEAD" /tmp/output.gguf
npm run build -- /tmp/map.json /tmp/output.gguf 7088
CHROMIUM=/pfad/zu/chromium FULL=1 python smoke.py
```

Der Export braucht NumPy und das gguf-Paket von llama.cpp. Der Browsertest braucht Playwright. Der optionale vierte Parameter ist eine kurze sichtbare Kennzeichnung des Trainingsstands. Der Export vergleicht den Modellhash und prüft die GGUF-Projektion gegen den NPZ-Adapter. Der optionale eingebettete Adapter lässt sich weglassen und später im Chat auswählen.

**Agenten-Chat** verwendet in der lokalen Standardkonfiguration [Qwen3-1.7B-Q4_K_M.gguf](https://huggingface.co/unsloth/Qwen3-1.7B-GGUF/resolve/d7f544eead698dbd1f15126ef60b45a1e1933222/Qwen3-1.7B-Q4_K_M.gguf) mit SHA-256 `b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897`. Der Browser legt für die gemeinsame Ein- und Ausgabematrix eine separate virtuelle Ausgabematrix an. Der LoRA-Adapter ändert ausschließlich die Ausgabe. Die Originaldatei bleibt unverändert. Nur vertrauenswürdige Modelle und Adapter laden.

Der Browser nutzt wllama mit einem CPU-Thread. Die Datei wird beim ersten Fragen geprüft und geladen. Im Chat stehen Qwen3 1,7B und 0,6B lokal zur Verfügung. Beim Modellwechsel die passende GGUF-Datei wählen. Die 85 Rollenadapter und der gemeinsame Lernadapter gelten für 1,7B. Das Mini-Modell läuft ohne diese Adapter. Dory benötigt einen lokalen Server mit eigenem Modell. Das vollständige Python-Harness und die Lean-Laufzeit sind nicht im Browser enthalten.

## Geführter Pfad und Analyse

- [Pfad](https://www.ananta.de/codecompass/lean-3d.html#guide) führt durch Domänen, Quellordner, Dateien und Einträge. Weitere Zeilen lassen sich beim Scrollen oder per Knopf in Fünfer- oder Zehnerschritten laden. Die Nummern auf der Fläche sind Navigationshilfen. Ihre Positionen haben keine mathematische Bedeutung. Die gelben Punkte markieren numerisch bekannte Nullstellen. Netz zeigt die Gruppierung.
- Ananta führt durch den Beleg, Infinity bietet Einstiegsbeispiele und Luna kurze Verständnisfragen zur Domäne. Diese Übungen sind kuratiert und unabhängig vom Chatmodell. Die Figuren stammen aus ananta888/ananta, Revision a4c8b17, frontend-angular/src/assets/ananta-trio. Die SVG-Spur folgt der Kameraprojektion.
- Vorlesen bevorzugt lokale deutsche Systemstimmen. Über „♫ Stimmen“ sind pro Figur Stimme, Hörprobe und Tempo einstellbar. Bei ausdrücklicher Auswahl einer Online-Stimme kann Text an den Sprachdienst gehen. Die einfache Ersatzstimme meSpeak 2.0.2 läuft nur nach Auswahl in einem separaten Worker. Den Quellstand der mitgelieferten Sprachausgabe enthält das [npm-Paket](https://registry.npmjs.org/mespeak/-/mespeak-2.0.2.tgz). Die Figuren bewegen sich zur Orientierung. Es wird kein Mikrofon benötigt.
- [Analyse](https://www.ananta.de/codecompass/lean-3d.html#analysis) übernimmt die Auswahl, sonst den Haupteintrag. Links mit #analysis?node= beziehen sich auf den jeweiligen Index. Direktlinks zu lokal importierten Projekten benötigen denselben Datenbestand. Quelle und Fundstellen sind über das Thema erreichbar.
- Die lokale Suche bewertet Worttreffer in Namen und Text sowie unmittelbare Nachbarschaft. Sie ergänzt bis zu drei Belege. Die Vorschau zeigt gekürzte Auszüge. Die Quellenliste unter der Antwort protokolliert die mitgegebenen Belege. Sie bestätigt keine Aussage des Modells.

## Anbieter und Datenschutz

Lokal ist voreingestellt. Optional kann der Besucher einen eigenen API-Schlüssel für DeepSeek oder OpenRouter angeben. Dafür nur einen Schlüssel mit Ausgabenlimit in einer vertrauten Umgebung verwenden. Die Seite speichert ihn nur im laufenden Tab. Die Anfrage geht vom Browser an den gewählten Anbieter. Es gibt keinen Proxy, automatischen Anbieterwechsel oder automatischen Wiederholungsversuch. OpenRouter kann Anfragen an Modellanbieter weiterleiten.

Erst die Einzelanfrage oder die Trio-Schaltfläche sendet Frage, ausgewählte Belege und optional den aktivierten Entwurf. Die Trio-Runde übergibt die bisherigen Antworten an die nächste Rolle und verbraucht bis zu drei Anfragen. Es können Kosten entstehen. Keine vertraulichen Projektinhalte an externe Dienste geben. Modell und Adapter werden nicht hochgeladen.

## Weitere Browserprüfungen

Nach dem Lean-Build mit Playwright starten. Die Anbietertests simulieren die Antworten im Browser ohne persönliche Schlüssel oder externe Modellaufrufe.

```sh
CHROMIUM=/pfad/zu/chromium python smoke_analysis.py
CHROMIUM=/pfad/zu/chromium python smoke_providers.py
```

## Lernprofil

L1 bis L5 öffnet das Profil in Pfad und Analyse. Die fünf Stufen steuern die Anweisungen für alle Chatrollen. Die Domänenübungen haben zwei Fragen je Domäne mit abgestuften Zusatzaufgaben. Die vorhandenen Lernkarten bleiben im Original erhalten. Das Quiz zählt Versuche einschließlich Wiederholungen und bewertet keine freien Begründungen.

Stufe und Vorwissen lassen sich getrennt für Projekt, Domäne und Quellordner festlegen oder von oben übernehmen. Dateien und Sätze gehören zum Profil ihres Ordners. Ein gesetzter Wert bleibt beim Ändern der übergeordneten Ebene erhalten. Die Einstellungen und Quizstände liegen im lokalen Browserspeicher, getrennt nach Projektquelle. Wer ein Browserprofil teilt, teilt auch den Lernstand. Bei externen Anfragen werden aktive Stufe und markierte Fähigkeiten mitgesendet. Die Quizstatistik bleibt lokal.

Nach dem Lean-Build prüft `python smoke_learning.py` Vererbung, Wechsel zur Analyse, Neuladen und die Auswahl simulierter Stimmen.

## Fish Audio S3 Pro Free

Im Pfad oder in der Analyse **Stimmen** öffnen und die Sprachausgabe ausdrücklich aktivieren. Der Chat bleibt unabhängig. Für einen persönlichen OpenRouter-Schlüssel gilt nur der aktuelle Tab. Der Browser sendet den Vorlesetext an OpenRouter und Fish Audio. Die Stimmwahl verwendet öffentliche Fish-Referenzen für [Ananta](https://fish.audio/m/a569d5af70c04cc1a8228ed3116de8a9/), [Infinity](https://fish.audio/m/88b185f908c04ebea8b6ff642c8fea82/) und [Luna](https://fish.audio/m/baec97cc8d8044099a24bddb3ddacbd3/). Die Hörprobe zeigt, ob die jeweilige Referenz aktuell beim [Gratis-Endpunkt](https://openrouter.ai/fish-audio/s3-pro:free) funktioniert. Die Verfügbarkeit ist nicht garantiert.

Bei Fehler, Limit oder Zeitüberschreitung übernimmt die gewählte Browserstimme ab dem betroffenen Abschnitt. Ohne geeignete Stimme springt bei aktivem Fish die Offline-Ersatzstimme ein. Bei Schlüssel-, Limit- und Serverfehlern pausieren neue Netzversuche mindestens eine Minute. Keine kostenpflichtige Ausweichroute. Stopp bricht eine laufende Anfrage ab.

### Übergabe an den Betreiber von webrtc.ananta.de

1. Den Viewer mit dem bestehenden Lean-Datensatz und Adapter bauen. Beim Ausliefern auf HTTPS nur nach Einrichtung des Gateways im HTML-Kopf `<meta name="cc-speech" content="session">` ergänzen. Das aktiviert die Option „Gemeinschaftszugang nutzen“. Die statische Version funktioniert unabhängig davon mit eigenem Schlüssel.
2. Im Gateway `POST /codecompass/api/audio/speech` mit eigener Keycloak-Serversitzung (sicheres HttpOnly-Cookie), Origin-Prüfung, Rollen, Quoten und administrativer Drosselung bereitstellen. Keine Cookies oder Browser-Header an den Anbieter durchreichen. Der Client wartet maximal 45 Sekunden. Wer einen eigenen Schlüssel verwendet, ruft OpenRouter direkt auf.
3. Nur die Felder `input` (1 bis 1200 Zeichen), `speed` (0.7 bis 1.3), `voice` (eine der drei IDs in app/fish.ts), `model` (exakt `fish-audio/s3-pro:free`) und `response_format` (mp3) akzeptieren. Serverseitig neuen Request ausschließlich an https://openrouter.ai/api/v1/audio/speech mit dem dort verwalteten OpenRouter-Secret senden. Keine Weiterleitungen, Alternativmodelle oder Protokollierung von Text und Schlüsseln. Bei fehlendem Gratis-Angebot ablehnen.
4. MP3 als audio/mpeg mit Cache-Control no-store zurückgeben. Fehler als HTTP 401, 403, 429 (ggf. Retry-After in Sekunden) bzw. 5xx melden. Für persönliche Schlüssel in der CSP connect-src https://openrouter.ai erlauben.
5. Mit drei Hörproben und einer Trio-Antwort die echten Stimmen prüfen. Für den Regressionstest nach dem Build mit Playwright, Chromium und ffmpeg `python smoke_fish.py` ausführen. Er nutzt simulierte HTTP-Antworten und echte MP3-Dekodierung ohne Anbieteraufrufe.

## Wikipedia und Lean

Das Offline-Paket enthält 119 ausgewählte Artikelanfänge mit Versionslinks und einen Graphen aus Verweisen der ganzen Artikel. Quellen sind gekürzt, Formeldarstellung kann abweichen. Auszüge und Bearbeitungen aus der deutschsprachigen Wikipedia stehen unter [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Die jeweilige Versionsgeschichte nennt die Mitwirkenden. Der Hintergrund ersetzt keine Lean-Prüfung.

- [Import und Veröffentlichung eigener Bestände](wiki/README.md) mit dem optionalen Pfad `./wiki/current/manifest.json`. Das vollständige dewiki-Archiv ist nicht mitgeliefert.
- [Sechs einzeln ladbare Versuchsadapter](wiki_train/README.md) für Ananta, Infinity und Luna. Standardmodell für belastbare Vergleiche ohne diese experimentellen Adapter belassen.
- [Lean-Vergleich, Browser-Benchmark und Gateway-Prüfung](wiki_eval/README.md). Der Viewer integriert die Oberflächenänderungen aus meet-fish-gateway ac22324. Die Serverkonfiguration bleibt separat.
- Wikipedia-Belege: bis zu zwanzig bei API-Modellen, zwei beim Browsermodell. Der Zähler erklärt das Limit; die Auswahl lässt sich einzeln oder insgesamt entfernen. Wechsel zum Browser mit mehr als zwei Belegen erfordert eine manuelle Reduktion, damit keine Quelle stillschweigend fehlt.
- Nach dem üblichen Viewer-Build mit gesetztem CHROMIUM bei Bedarf `python smoke_wiki.py` ausführen. Die Datei enthält Tests mit simulierten Anbietern. Sie erzeugt keine echten Kosten.

### Interaktive 3D-Lernreise

In Analyse und Pfad sowie an Wiki-Artikeln öffnet **3D-Lernreise** ein drehbares
Funktionslabor. Die gewählte Figur leitet mit der aktuellen Lernstufe durch
Verstehen, Experiment und Kurztest; Messwerte werden mit der nächsten
expliziten Chat-Anfrage übermittelt. Mathematische Beispiele sind fest
definiert und als Beispiele beschriftet. Nicht unterstützte Begriffe erhalten
eine allgemeine quadratische Übung, keine vorgetäuschte Formel.

Nach dem Build: `node check-remote-context.mjs` (simulierter Anbieter; kein API-Key).
`VIEWER_HTML=... WIKI_DIR=... PLAYWRIGHT_MODULE=... node smoke_wiki_selection.mjs`
prüft die realen vollständigen Wiki-Daten mit 20 Quellen auf Desktop und die
interaktive Summe-Lernreise; PUBLIC_TEST=1 nutzt das öffentliche HTML/den
öffentlichen Wiki-Index, Modellantworten bleiben simuliert.

R16: Die 3D-Lernreise enthält jetzt 14 thematische Experimente plus eine
klar gekennzeichnete allgemeine quadratische Übung. Neu: Subtraktion,
Multiplikation, Betrag/Abstand, Sinus/Phase, Exponentialfunktion,
Differenzenquotient/Grenzwert, bestimmtes Integral, komplexer Betrag,
Quotient und diskrete ganzzahlige Potenzen. Ein geführter Vergleich zeigt
zwei mathematisch bestimmte Messpunkte (blau vorher, rot nachher) und
erklärt den Unterschied; der ausgewählte Agent erzählt. Bei geöffnetem
Wiki-Artikel erscheint seine tatsächliche Revision, Abschnitt und ggf.
Artikelnetz-Verbindung. Der Quelleninhalt geht weiterhin nur über die
explizite Quellenwahl an einen KI-Anbieter. Ein ungeprüftes Thema bleibt
als allgemeines Beispiel gekennzeichnet. Die Simulation ist kein Lean-Beweis.

`node check.mjs` prüft die Zuordnung, Definitionsbereiche, diskreten Parameter
und Zahlenwerte der Experimente. `smoke_wiki_selection.mjs` prüft zusätzlich
die echte Wiki-Revision im Labor sowie den Integral-Vergleich (2 → −2),
unveränderte Quellenauswahl, Summe und Quiz in Chrome und Firefox.
