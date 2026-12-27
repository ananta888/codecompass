# Meet und lokale Agenten

Der Viewer enthält einen ausdrücklich freizugebenden Arbeitsablauf für ein verbundenes Gerätepaar. Pro Gerät läuft ein eigenes Browser-Qwen mit der lokal gewählten Rolle und einem optionalen Adapter. Der Arbeitsauftrag wechselt das Gerät, die Modellgewichte bleiben lokal. Es entsteht kein gemeinsamer Grafikspeicher.

1. Im selben freigegebenen Raum die Verbindung zur anderen Person prüfen. Beide erlauben die Zusammenarbeit ausdrücklich.
2. Eine öffentliche Frage mit höchstens 700 Zeichen eingeben. Die andere Seite liest sie und startet ihr Modell. Sie prüft den Entwurf vor der Rückgabe.
3. Der erste Agent kann die erhaltene Antwort lokal prüfen. Die Person gibt die Rückmeldung als Folgefrage frei. Pro Generierung gelten 64 Ausgabetokens. Keine automatische Schleife.
4. Über „Freigabe beenden“ oder durch Verlassen des Raums abbrechen. Die Gegenseite kann bereits empfangenen Text behalten. Keine vertraulichen Inhalte freigeben.

## Im echten Ananta Meet (R17 / R1e)

1. Auf https://webrtc.ananta.de anmelden, einem **Pair** (genau zwei menschliche
   Teilnehmer) beitreten und verschlüsselte Verbindung abwarten.
2. Beide öffnen im CodeCompass-Raumbereich **Pair-Agenten öffnen**.
   Im eigenen Viewer jeweils **Zusammenarbeit erlauben**. Die Aufgabe-Senden-
   Schaltfläche bleibt bis zur Zustimmung der Gegenseite deaktiviert.
3. Das rechnende Gerät wählt **Browser-Modell einrichten**, eine lokale
   GGUF-Datei (0,6B oder 1,7B) und lädt sie ausdrücklich. Die Modellgewichte
   bleiben auf diesem Gerät. Es kann mit einem eigenen LoRA arbeiten.
4. Eine öffentliche Aufgabe senden. Die Gegenseite liest die Aufgabe,
   startet die lokale Generierung ausdrücklich, prüft den Entwurf und
   gibt die Antwort frei. Der Empfänger sieht die gemeldete Modellart,
   bereits geladen/Kaltstart und Dauer, aber keinen verifizierten Beweis
   der fachlichen Richtigkeit. Kein Server-Fallback und keine automatischen
   Modellaufrufe.
5. Die Freigabe endet beim Widerruf, Verlassen, Wechsel von Teilnehmer,
   Raum, Routing-Epoch, Logout, Viewer-Schluss/Navigation oder nach
   spätestens 10 Minuten. Ein neuer Link benötigt erneut Zustimmung.

Die eigenständige Meet-Autorität `meet-overlay-membership-v1` nutzt den
bereits serverseitig authentifizierten Pair-Join und die aktuelle
verschlüsselte Overlay-Mitgliedschaft, nicht ein vorgetäuschtes Hub-Ticket.
Nur ein explizit geöffnetes gleichursprüngliches Viewer-Fenster erhält
die begrenzte Schnittstelle; Meet-Zugangstokens werden nicht kopiert.
Protokoll: beidseitige Consent-Nonces, Pair- und Route-Epoch, Ziel/Absender,
4-KiB-Limit, begrenzte Auftrags-ID-Replays und asynchrones Send-Ergebnis.
Ein Widerruf bricht lokale Generierung ab und ignoriert verspätete Ergebnisse.
Die Antworten werden nicht automatisch als richtig angenommen.

## Separater Hub-Anschluss (bestehender Vertrag)

Der Code ist in [app/meet.ts](app/meet.ts) und [app/chat.ts](app/chat.ts). Die Anzeige bleibt ohne Host-Verbindung verborgen. Die separate Hub-Integration bleibt unabhängig von der produktiven Pair-Anbindung oben. Anantas [PeerLinkSession](https://github.com/ananta888/ananta/blob/b2d161fd44de500b3c14203bfefb0247cd2bc831/frontend-angular/src/app/services/peer-overlay/peer-media-fanout.ports.ts) hat sendOpaque, aber noch keinen allgemeinen Empfangs-Callback in diesem Vertrag. Beim Betrieb muss der Host einen eigenen empfangenden Nachrichtenkanal und den autorisierten Raumkontext zur Verfügung stellen.

Nach serverseitiger Prüfung von Raum, Teilnehmerpaar, Ticket, Berechtigung und Kanalbindung im vertrauenswürdigen Viewer-Fenster ausführen. Die folgenden Werte kommen aus der Meet-Sitzung. Keine Tickets aus einer eingehenden Nachricht übernehmen.

```ts
const link: HubRoomLink = {
  room: verifiedRoomId, ticket: validatedTicket, data: session.data,
  receive: subscribeToAgentBytes, // gibt die Abmeldefunktion zurück
  authorized: isCurrentAuthorizedPeer,
  revoked: roomAbortController.signal
};
window.dispatchEvent(new CustomEvent('codecompass-meet', {detail:link}));
```

Der Host muss bei Widerruf, Verbindungsabbruch, Raumwechsel und Ticketwechsel sofort abbrechen. Das lokale Event ist keine Anmeldung. Der Browser prüft zusätzlich Absender, Ziel, Raum, Routenversion, Ablaufzeit, Größe, Auftrags-ID und lokale Freigabe. Ein neuer Link ersetzt den bisherigen und erfordert erneute Zustimmung. Keine Verteilung privater Fragen per Broadcast. Keine Server-Schlüssel, kein kostenpflichtiger Ersatzdienst und keine Nutzung als Trainingsdaten. Ein laufender Ladevorgang kann nach Abbruch noch zu Ende laden, sein Ergebnis wird nicht gesendet.

## Test

Ab viewer nach dem Build mit Playwright und CHROMIUM im Environment:

```sh
TEST_RELAY=1 python smoke_meet.py
TEST_RELAY=1 python smoke_meet.py /pfad/zum/Qwen3-0.6B-Q4_K_M.gguf
```

Zwei getrennte Browser, synthetische Raumtickets und Weiterleitung der Nachrichten im Testprozess. Ohne TEST_RELAY versucht der Test ein echtes WebRTC-Paar. In der isolierten Testumgebung wurden auf beiden Seiten null ICE-Kandidaten gefunden. Der Live-Raum und die produktive Autorisierung sind damit unbestätigt.

### Aktuelle Abnahme

`node check-pair.mjs`: synthetische Inferenz, Freigaben, Zustellfehler,
Abbruch und verspätete Antwort. Der tatsächliche lokale Browser-Test in
webrtc-minimize-server `test/codecompass-pair-agents.browser.test.js`
verwendet einen echten isolierten authentifizierten Pair-Server und zwei
Browser. Optional CC_BROWSER_MODEL mit der exakten Mini-GGUF. Gleicher
Rechner ist kein Nachweis zweier physischer Geräte. Das reale Qwen3 0,6B
antwortete auf 1+1 korrekt mit „1 + 1 = 2“ (56,023 s warm, CPU-WASM).
Das anspruchsvollere Integral-Grenzentausch-Beispiel war nicht korrekt
(Aufgabenliste bzw. 2 statt −2); keine Behauptung allgemeiner Mathematikqualität.

Öffentliche R17b-Abnahme: Echte Chromium-/Firefox-Browser in einem privaten
authentifizierten Pair am öffentlichen Server, Qwen3 0,6B lokal auf dem
empfangenden Browser, korrekte Antwort 1 + 1 = 2 (warm 63,520 Sekunden),
explizite Freigabe und verschlüsselte Rückgabe. Widerruf, Trennen und
Verlassen bestanden; keine Provider-POSTs, kein Capture. Synthetische
Testkonten entfernt. Gleicher Rechner; unabhängige Geräte noch offen.
