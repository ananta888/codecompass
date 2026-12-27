# Meet und lokale Agenten

Der Viewer enthält einen experimentellen Arbeitsablauf für ein verbundenes Gerätepaar. Pro Gerät läuft ein eigenes Browser-Qwen mit der lokal gewählten Rolle und einem optionalen Adapter. Der Arbeitsauftrag wechselt das Gerät, die Modellgewichte bleiben lokal. Es entsteht kein gemeinsamer Grafikspeicher.

1. Im selben freigegebenen Raum die Verbindung zur anderen Person prüfen. Beide erlauben die Zusammenarbeit ausdrücklich.
2. Eine öffentliche Frage mit höchstens 700 Zeichen eingeben. Die andere Seite liest sie und startet ihr Modell. Sie prüft den Entwurf vor der Rückgabe.
3. Der erste Agent kann die erhaltene Antwort lokal prüfen. Die Person gibt die Rückmeldung als Folgefrage frei. Pro Generierung gelten 64 Ausgabetokens. Keine automatische Schleife.
4. Über „Freigabe beenden“ oder durch Verlassen des Raums abbrechen. Die Gegenseite kann bereits empfangenen Text behalten. Keine vertraulichen Inhalte freigeben.

## Anschluss für den Meet-Betreiber

Der Code ist in [app/meet.ts](app/meet.ts) und [app/chat.ts](app/chat.ts). Die Anzeige bleibt ohne Host-Verbindung verborgen. Die produktive Meet-Integration fehlt. Anantas [PeerLinkSession](https://github.com/ananta888/ananta/blob/b2d161fd44de500b3c14203bfefb0247cd2bc831/frontend-angular/src/app/services/peer-overlay/peer-media-fanout.ports.ts) hat sendOpaque, aber noch keinen allgemeinen Empfangs-Callback in diesem Vertrag. Beim Betrieb muss der Host einen eigenen empfangenden Nachrichtenkanal und den autorisierten Raumkontext zur Verfügung stellen.

Nach serverseitiger Prüfung von Raum, Teilnehmerpaar, Ticket, Berechtigung und Kanalbindung im vertrauenswürdigen Viewer-Fenster ausführen. Die folgenden Werte kommen aus der Meet-Sitzung. Keine Tickets aus einer eingehenden Nachricht übernehmen.

```ts
const link: RoomLink = {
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
