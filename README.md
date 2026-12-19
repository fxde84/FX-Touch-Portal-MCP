# FX Touch Portal MCP

[![Offline-Prüfung](https://github.com/fxde84/FX-Touch-Portal-MCP/actions/workflows/offline.yml/badge.svg?branch=main)](https://github.com/fxde84/FX-Touch-Portal-MCP/actions/workflows/offline.yml)

FX Touch Portal MCP stellt einem lokalen MCP-Client ausgewählte Funktionen von Touch Portal bereit. Die Kommunikation läuft über Standard-Ein- und -Ausgabe (stdio). Das Plugin und die Testprogramme verwenden lokale Verbindungen.

**Entwicklungsstand 0.5.0 von FXDE84.** Mit der Simulation lassen sich Werkzeuge, Fehlerfälle und Hintergrundaufträge ohne Touch-Portal-Installation ausprobieren. Für den Gerätebetrieb gibt es bisher einzelne, speziell eingerichtete Prüfwege. Ein allgemeiner Seitenimport oder eine Fernsteuerung des Editors ist noch nicht verfügbar.

## Schnellstart unter Windows

Git, Node.js 24 und Python 3.12 installieren. Für die vollständige Browserprüfung wird zusätzlich Google Chrome benötigt.

```powershell
git clone https://github.com/fxde84/FX-Touch-Portal-MCP.git
cd FX-Touch-Portal-MCP
npm ci --ignore-scripts --no-audit --no-fund
node cli.cjs --simulation get_capabilities
node cli.cjs --simulation get_status
node cli.cjs --simulation run_connection_test
```

Der simulierte Status meldet `source: simulation` und `roundtrip: untested`. Erst der Verbindungstest löst einen simulierten Rundlauf aus. `paired: true` bezieht sich dabei auf die künstliche Gegenstelle.

## MCP-Client einrichten

Den absoluten Pfad an den lokalen Klon anpassen. Der Client startet Node direkt. Ein Beispiel für Clients mit einer JSON-Konfiguration folgt hier.

```json
{
  "mcpServers": {
    "fx-touch-portal": {
      "command": "node",
      "args": ["C:/Projekte/FX-Touch-Portal-MCP/mcp.cjs", "--simulation"]
    }
  }
}
```

| Startoption | Verfügbare Funktionen | Gerätezugriff |
|---|---|---|
| `--simulation` | Status, Verbindungstest, Profile, Zustände und feste Testfälle | keiner |
| `--jobs-simulation` | Testaufträge einreihen, abfragen und abbrechen | keiner |
| `--ausrichtung-simulation` | Drehmeldungen und Seitenwechsel modellieren | keiner |
| `--host-rundlauf` | Status und begrenzte Testreihen mit r002 | lokal, Ereignis nur bei aktivem Test |
| `--live-rundlauf` | Eine zeitlich begrenzte Testreihe mit r002 | lokal, Ereignis nur bei aktivem Test |
| `--ausrichtung-live` | Letzte Drehmeldung für phone oder tablet aus r005 lesen | lokal, Geräteabnahme offen |

`get_capabilities` meldet die Werkzeuge des gestarteten Servers. Ein Client kann die Auswahl weiter einschränken. Der Aufruf prüft weder eine Installation noch eine aktuelle Geräteverbindung.

## Entwicklung

```powershell
npm test
python -B scripts/gesamt.py
```

Der zweite Befehl umfasst die Node-Tests, Archivvergleiche, Labor- und Browserprüfungen und isolierte Prozessläufe. Er benötigt einen Git-Klon und lokale Loopback-Verbindungen. Das Ergebnis steht bei Erfolg in `.build/gesamt.json`. Desktop und Geräte werden separat geprüft. Es erfolgen keine Installation und kein Zugriff auf Discord oder OBS.

[Projektstruktur](docs/struktur.md) · [Architektur und Prüfgrenzen](docs/architektur.md) · [Hintergrundaufträge](docs/auftraege.md) · [Änderungen](CHANGELOG.md) · [Planung](ROADMAP.md)
