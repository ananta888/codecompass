# Qualität eines CodeCompass-Index prüfen

Mit `codecompass quality` wird ein bestehender Index erneut mit den Quelldateien verglichen. Die Prüfung erstellt und verändert keinen Index. Ein Bericht ohne Fragen misst die Integrität des Graphen. Ein Qualitätsvergleich der Suche braucht zusätzlich beschriftete Aufgaben.

## Eigener Quellstand

Index, Fragen und Berichte am besten außerhalb des zu untersuchenden Verzeichnisses aufbewahren. Der Standardname des Manifests leitet sich vom Indexnamen ab. Für einen abweichenden Namen unterstützt die Prüfung `--manifest`.

```bash
python -m pip install '.[adapters]'
codecompass index --repo . --index ../graph.json --strict
codecompass quality --repo . --index ../graph.json --pretty
codecompass quality --repo . --index ../graph.json --cases ../questions.json > ../before.json
```

Nach einer Änderung den Index aktualisieren und dieselben Fragen mit der früheren Messung vergleichen.

```bash
codecompass index --repo . --index ../graph.json
codecompass quality --repo . --index ../graph.json --cases ../questions.json --baseline ../before.json
```

Bei einer Verletzung liefert die Prüfung Exitcode 1. Die Ausgabe enthält `passed`, `metrics`, `issue_count`, bis zu 50 Fehlerdetails in `issues` sowie die beobachteten Suchpfade je Fragen-ID. Leere Messgrößen ohne Grundgesamtheit stehen auf `null`. Der Vergleich verwirft eine fehlende Messgröße, wenn dafür eine Grenze verlangt wurde.

## Beschriftete Fragen

Dieses Beispiel passt zum Repository unter `tests/fixtures/sample_repo`. Die Zahlen sind vorgeschlagene Mindestwerte für dieses Beispiel.

```json
{
  "cases": [
    {"id": "p1", "query": "Calculator", "paths": ["samplecalc/core.py"]},
    {"id": "a1", "query": "main", "paths": ["app/main.py", "samplecalc/cli.py"]},
    {"id": "n1", "query": "FictitiousXYZ987", "paths": []}
  ],
  "thresholds": {"hit_at_5": 1, "negative_empty": 1}
}
```

Eine JSON-Liste ohne Grenzwerte ist ebenfalls zulässig. TSV verwendet die Kopfzeile `id`, `query`, `paths`, durch Tabulatoren getrennt. Mehrere Pfade mit `|` verbinden und leere Erwartungen als `-` angeben. Zulässig sind bis zu 1000 Fragen, eindeutige IDs, maximal fünf unterschiedliche erwartete Pfade je Frage und bis zu 4096 Zeichen pro Frage. Alle Pfade müssen im aktuellen Manifest vorkommen.

| Messwert | Bedeutung | Erlaubte Entwicklung |
|---|---|---|
| top1, hit_at_5 | Anteil eindeutiger Aufgaben mit Treffer auf Platz 1 beziehungsweise unter den ersten fünf | mindestens Grenzwert |
| mrr_at_5 | Mittelwert der inversen ersten Rangposition bei eindeutigen Aufgaben, sonst null Punkte | mindestens Grenzwert |
| ambiguous_recall | Mittlerer Anteil der erwarteten Pfade bei mehrdeutigen Aufgaben | mindestens Grenzwert |
| ambiguous_complete | Anteil mehrdeutiger Aufgaben, bei denen alle erwarteten Dateien gefunden wurden | mindestens Grenzwert |
| negative_empty | Anteil von Negativfragen mit leerer Dateiliste | mindestens Grenzwert |
| unresolved_rate | Anteil unaufgelöster statisch erkannter Python-Aufrufe innerhalb eines erkannten Symbols | höchstens Grenzwert |
| ambiguous_name_rate | Anteil verschiedener Paare aus Sprache und Symbolname mit mehreren Definitionen | höchstens Grenzwert |

Ohne Grenzwerte und Vergleichsbericht werden Suchwerte rein informativ ausgegeben. Ein früherer bestandener Bericht setzt die Grenzen der gemessenen Raten. Die Fragen müssen bytegleich bleiben. Ein geänderter Quellstand ist dafür zulässig. Bei der Sonderform `reports/core-baseline.json` muss auch das Manifest des archivierten Korpus übereinstimmen. Eine Änderung der Quelldateien kann eine geänderte Auflösungsrate erklären. Das Prüfergebnis braucht dann fachliche Einordnung.

## Integrität und Grenzen

- Der Bericht kontrolliert die aufgenommenen Pfade, Dateihashes, Manifest-ID, eindeutige Knoten, Quellzeilen, Zuordnungen zu Dateien, Endpunkte, Konfidenzen und Herkunft der Kanten. Für Python werden Symbolpositionen und Aufrufziele aus den aktuellen Quellen erneut berechnet. Dabei wird der vorhandene statische Parser wiederverwendet.
- Abweichende Dateien, beschädigte Artefakte, Parserfehler, nicht auflösbare deklarierte Brücken und mehrdeutige HTTP-Ziele führen zum Fehlschlag. Unbekannte HTTP-Routen werden gezählt, da ein Dienst außerhalb des Projekts liegen kann. `http_calls` und `bridge_calls` zählen die jeweiligen strukturellen Kanten. `cross_language_edges` zählt alle strukturellen Kanten zwischen Dateien verschiedener Sprachen.
- Fremdsprachenfehler und Vertragsdiagnosen stammen aus dem vom Indexer erzeugten Manifest. Die Prüfung führt weder die Anwendung noch einen Compiler aus. Sie prüft keine mathematische Korrektheit. Bibliotheksaufrufe und dynamische Bindung können zur Python-Fehlerrate beitragen. Mehrfach verwendete Namen können beabsichtigt sein.
- Die Hashwerte identifizieren den untersuchten Inhalt. Sie authentifizieren den Herausgeber nicht. Die Suche wird über Dateipfade ausgewertet. Textausschnitte und generierte Antworten werden dabei fachlich nicht bewertet.

## CI

Der Workflow `.github/workflows/quality.yml` installiert die Parser, führt die Prüftests aus, kontrolliert den aktuellen Quellstand und vergleicht die Suche auf dem archivierten Korpus mit der eingefrorenen Ausgangsmessung. Er benötigt ausschließlich Lesezugriff auf das Repository. Für einen lokalen Lauf der Vertragstests genügt `python -m unittest tests.test_quality tests.test_core_benchmark`. Die Details zur Archivmessung stehen in [core-benchmark.md](core-benchmark.md).
