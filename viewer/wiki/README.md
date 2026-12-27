# Deutsche Mathematik-Wikipedia für CodeCompass

Die Eingabe kann ein [aktueller XML-Export von dewiki](https://dumps.wikimedia.org/other/mediawiki_content_current/dewiki/) sein. [Wikimedia dokumentiert das Format hier](https://wikitech.wikimedia.org/wiki/MediaWiki_Content_File_Exports). Das mitgelieferte Startpaket deckt eine Auswahl ab. Artikel erklären Fachbegriffe. Ob ein Lean-Satz bewiesen wurde, kann der Artikelindex nicht entscheiden.

## Gesamten deutschen Export mit wenig freiem Speicher verarbeiten

Ab `viewer`, Python 3.11 oder neuer mit SQLite FTS5. Die beiden Durchläufe lesen alle XML-Teile desselben Stichtags. Der erste ermittelt Kategorien und Weiterleitungen. Der zweite erfasst auch Artikel ohne Formeln oder mathematische Stichwörter, wenn eine explizite Kategorie passt. Die Eingangsdateien werden nacheinander in Blöcken zu 32 MiB pro Worker gelesen. Der gesamte Rohdump wird dabei zweimal übertragen. Es bleiben gefilterte Zwischendaten, SQLite und Browserdateien auf der Platte.

```bash
python3 wiki/prepare_math.py --snapshot 2026-12-01 --work /var/tmp/cc-wiki \
  --workers 2 --depth 10 --output /srv/wiki/math-20261201
python3 wiki/portable.py /srv/wiki/math-20261201 Mathematik.ccwiki
sha256sum Mathematik.ccwiki
```

- Für die Erkundung denselben ersten Befehl mit `--plan` aufrufen. `--include` fügt eine Startkategorie hinzu. `--exclude` sperrt einen Zweig. Beide Optionen sind wiederholbar. Die Tiefe gilt ab jeder Startkategorie. In `categories.json` steht die kürzeste Entfernung jeder erreichten Kategorie.
- Nach Abbruch können fertig geprüfte Teile desselben Stichtags weiterverwendet werden. Für den Ausgabeordner und seine benachbarte SQLite-Datei freie Namen wählen. Ein unterbrochener Teil wird neu geladen. Nur der optionale Modus `--preview` beschränkt sich auf Formel- und Schlagwortkandidaten. Eine Vorschau kann nicht als Server-Index aktiviert werden.
- Die Dateiprüfung vergleicht den SHA-256-Wert aller heruntergeladenen Teile mit der Wikimedia-Liste. Nach dem Export prüft sie jeden Titel, die Artikelzahl und die Prüfsumme jeder Teildatei. Das belegt die Übertragung und Zuordnung, keine lückenlose fachliche Abdeckung.
- Im aktuellen Viewer unter **Analyse → Chat → Wikipedia · Mathematik → Dump öffnen** die Datei wählen. Über **Suchen** die Titel des ganzen Pakets durchsuchen. Die Artikeltexte und das lokale Verweisnetz werden in kleinen Gruppen geladen. Bis zu sechs Teile mit zusammen rund 12 MiB unkomprimierten JSON-Daten bleiben im Cache, bei größeren Einzelteilen mindestens einer. Der Suchindex benötigt zusätzlichen RAM. Die Datei wird nach dem Neuladen erneut gewählt.
- Ein oder zwei passende Belege vor der Agentenfrage markieren oder den besten lokal verfügbaren Treffer automatisch mitgeben. Auszüge können dabei an den ausgewählten Modellanbieter gelangen. Die Datei selbst wird nicht hochgeladen.

### Vorbereitetes Paket auf dem Webserver installieren

Nur ein vertrauenswürdiges Paket verwenden. Den erwarteten SHA-256-Wert unabhängig vom Download prüfen. Die bisherige Ausgabe stehen lassen. Zum Wechsel muss `current` fehlen oder ein symbolischer Link sein. In diesem Beispiel liefert der Webserver `/srv/wiki/current/` als `./wiki/current/` relativ zum Viewer aus.

```bash
python3 wiki/install_dump.py Mathematik.ccwiki /srv/wiki/version-20261201 \
  --sha256 "$EXPECTED_SHA256" --publish /srv/wiki/current
```

Das Programm prüft zuerst das gesamte Archiv und entpackt die einzelnen JSON-Dateien in einen neuen Ordner. Der Link wechselt erst nach erfolgreicher Prüfung. Nach dem Wechsel im Viewer **Server-Index** anklicken. Den Cache für Manifest und nummerierte Teile beim Versionswechsel gemeinsam erneuern. Für einen Rückwechsel den Link auf den vorherigen Ordner setzen. Für Offline-Nutzung entfällt dieser Schritt.

Die Tests laufen mit `cd wiki && python3 -m unittest discover`. Nach einem Viewer-Build aus `viewer` mit Playwright und Chromium `python3 smoke_dump.py Mathematik.ccwiki` ausführen. Optional exakte Titel als weitere Argumente angeben.

## Betrieb und Veröffentlichung

Die Befehle laufen ab dem Verzeichnis `viewer` auf einem POSIX-System mit Python 3.11 oder neuer und SQLite FTS5. Keine zusätzliche GPU oder Python-Bibliothek nötig. Den Build auf einer Maschine mit genügend freiem Platz außerhalb des Webroots ausführen. Den Webserver nur auf die fertigen Pakete zugreifen lassen.

```sh
python3 wiki/provision.py --work /var/lib/codecompass/wiki \
  --publish /srv/codecompass/wiki/current --snapshot 2026-12-01
```

Ohne `--apply` liest der Befehl nur die öffentliche Dateiliste und SHA256SUMS. Das Ergebnis enthält den verfügbaren und veranschlagten Platz in Byte pro Dateisystem. Für den geprüften Stand 2026-12-01 sind es vier Teile mit zusammen 11.672.357.019 Byte komprimierter Eingabe. Zusätzlich kalkuliert die Prüfung 8 GiB Arbeitsbereich und 4 GiB neue Ausgabe. Die tatsächliche Größe hängt von der Kategorienauswahl ab. Bei Platzmangel werden keine Dateien heruntergeladen. Das sind Schätzungen ohne Garantie. Ein vorheriger Cache wird nicht vom veranschlagten Platz abgezogen.

```sh
python3 wiki/provision.py --work /var/lib/codecompass/wiki \
  --publish /srv/codecompass/wiki/current --snapshot 2026-12-01 --apply
```

- Ohne `--snapshot` wählt das Werkzeug den jüngsten gelisteten Stand. Für reproduzierbare Pakete das Datum festlegen. Fehlen veröffentlichte Prüfsummen oder weichen Dateigrößen ab, bricht der Lauf ab.
- Die beiden Durchläufe lesen zuerst Kategorien und Weiterleitungen, dann Artikel. Im Regelfall wird jeder Teil einmal heruntergeladen, lokal zwischengespeichert und vor jedem Durchlauf geprüft. `--low-disk` hält nur einen Teil gleichzeitig vor und lädt dafür jeden Teil zweimal. Für einen kleinen Server empfiehlt sich ein externer Build mit anschließendem Transfer nur der fertigen JSON-Dateien.
- Je Ausgabe entsteht ein neues Verzeichnis neben `current`. Der bestehende relative symbolische Link wechselt erst nach Integritätsprüfung atomar. Ein echter Ordner am Ziel wird nicht ersetzt. Alten Stand aufheben und bei Bedarf per atomarem Linkwechsel reaktivieren. Keine zwei Veröffentlichungen parallel starten.
- Für `https://webrtc.ananta.de/codecompass/` muss der vorhandene Webserver `/codecompass/wiki/current/manifest.json` und die benachbarten `part-*.json` ausliefern. Vor dem SPA-Fallback als JSON mit `Cache-Control: no-cache` bedienen. In Containern das übergeordnete Verzeichnis mit Link und Zielen gemeinsam nur lesbar einhängen. Nach einem Versionswechsel im geöffneten Browser „Server-Index“ neu laden.
- Ein Versionswechsel überträgt keine Chats, Schlüssel oder Lernprofile. Erst ausdrücklich ausgewählte oder per Automatik freigegebene Passagen gelangen in die Modellanfrage.

## Eigener Dump und Suche

```sh
python3 wiki/index.py /daten/dewiki-*.xml.bz2 --root Mathematik --depth 10 \
  --output /tmp/mathematik-01 --database /tmp/mathematik-01.sqlite --snapshot 2026-12-01
python3 wiki/query.py /tmp/mathematik-01.sqlite 'Was ist ein Euler-Produkt?' --limit 3
python3 -m unittest discover -s wiki -p 'test_wiki.py'
```

Nur Dateien derselben Ausgabe kombinieren. Die XML-Daten müssen Artikel und Kategorieseiten der aktuellen Revision enthalten. Unterstützt werden XML, Bzip2 einschließlich Multistream, Gzip, einzeln verpackte XML-Dateien mit installiertem `7zz` sowie JSONL. Keine Revisionshistorien verwenden. Das Ausgabeverzeichnis muss leer sein. Die optionale neue SQLite-Datei außerhalb der Webausgabe enthält den Volltextindex, gerichtete Artikelkanten, Kategorien und Weiterleitungen. Die CLI bewertet Texttreffer mit BM25 und berücksichtigt Verweise der vier stärksten Treffer in beide Richtungen. Der Browser verwendet die eigene Suche aus `app/math-wiki.ts`.

Die Schätzung der Fachgrenzen folgt expliziten Kategorien bis zur angegebenen Tiefe ab „Mathematik“. Die Kategorien sind kein vollständiges Fachregister. Durch Vorlagen erzeugte Kategorien fehlen möglicherweise, fachfremde Querverbindungen können enthalten sein. Mit wiederholtem `--exclude` lässt sich die Traversierung einzelner Zweige sperren. Artikel mit anderen zulässigen Kategorien können weiterhin vorkommen. Vorlagen werden nicht ausgeführt. Wikitext wird vereinfacht, Formeln können unvollständig sein. Relevante Stellen an der verlinkten Originalrevision prüfen.

Bereits kuratierte deutschsprachige JSONL-Daten lassen sich mit `python3 wiki/index.py auswahl.jsonl --all --output /tmp/auswahl` importieren. Jede Zeile benötigt den Titel `title`, die numerische Revisions-ID `revision` und `text` oder `sections` mit `heading` und `text`. Optional sind Listen von Artikeltiteln in `links` und Kategorienamen in `categories`. Nur vertrauenswürdige dewiki-Exporte verwenden. Die Revision wird syntaktisch geprüft, der Artikeltext nicht online gegengeprüft.

Das Manifest verbindet Titel mit Teildateien und hält Prüfsummen und Mengen fest. `--shard-size` begrenzt die Artikelzahl je Datei. Die Standardgrenze beträgt 500 Artikel und etwa 4 MiB pro Teil, einzelne größere Artikel bleiben zusammen. Im Browser „Paket öffnen“ wählen und Manifest plus gewünschte Teile bis insgesamt 48 MiB laden. Der Server-Index lädt Teile bei Titelübereinstimmung nach.

## Quellen

Die bearbeiteten Wikipedia-Auszüge stehen unter [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Pro Artikel bleiben Titel, Bearbeitungshinweis, Lizenz und permanenter Link zur Revision mit Zugang zur Versionsgeschichte erhalten. Die Lizenz der Auszüge ist von der Softwarelizenz getrennt. Bei Weitergabe der Pakete diese Zuordnung und den Lizenzlink mitliefern.
