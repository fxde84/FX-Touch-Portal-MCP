# Änderungen

[English](CHANGELOG.md)

## Unveröffentlicht

- Bei Live-Verbindungstests mit r002 unterscheidet `dispatch` jetzt einen verhinderten Ping, einen unklaren Ausgang und einen bestätigten Rundlauf.

- Den Desktop-Rundlauf mit r002 und die getrennten Offline-Prüfungen für Transport und Rückbau dokumentiert.

- `--fachmodule-simulation` für Werkzeugstatus, synthetische Seitenwechsel und Paketprüfungen ergänzt.
- Rein lesenden r002-Verbindungsstatus auch für Profile ohne `events.dat` ergänzt.
- Offline-Prüfungen für Editor-Exporte, fehlende Wertdefinitionen, Seitenbeobachtungen und befristeten WebView-Speicher ergänzt.
- Englische und deutsche Dokumentation ergänzt. Englisch ist die Hauptsprache.

## 0.5.0 · Entwicklungsstand

- Quellen nach Anwendung, Modul und Integration geordnet. Generatoren verwenden getrennte Buildverzeichnisse.
- Lokalen Client aus dem Hintergrundexperiment gelöst. Paketpfade innerhalb der Plugin-Archive und die beiden öffentlichen Startdateien bleiben erhalten.

- Gemeinsamer MCP-Transport für Server und Seitenlabore.
- Statusabfrage und aktiver Verbindungstest getrennt. Das Feld `roundtrip` entfällt als Eingabe.
- Werkzeugübersicht pro Modus und isolierte Warteschlange für Simulationstests.
- Eigenständige Referenzquellen und getrennte Archivberichte für r003 und r005.
- Automatisierte Windows-Prüfung für den Hauptbranch, Entwicklungsbranches und Pull Requests.
