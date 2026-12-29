# FX Touch Portal MCP

[English](README.md)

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
      "args": ["C:/Projects/FX-Touch-Portal-MCP/mcp.cjs", "--simulation"]
    }
  }
}
```

| Startoption | Verfügbare Funktionen | Gerätezugriff |
|---|---|---|
| `--simulation` | Status, Verbindungstest, Profile, Zustände und feste Testfälle | keiner |
| `--fachmodule-simulation` | Werkzeugbewertung, synthetische Seitenmeldungen, Paketabhängigkeiten und Verbindungstest | keiner |
| `--jobs-simulation` | Testaufträge einreihen, abfragen und abbrechen | keiner |
| `--ausrichtung-simulation` | Drehmeldungen und Seitenwechsel modellieren | keiner |
| `--verbindungsstatus-live` | Lokale r002-Kopplung lesen und Werkzeugstatus auswerten | lokale Statusabfrage, Gerätewirkung ungeprüft |
| `--host-rundlauf` | Status und begrenzte Testreihen mit r002 | lokal, Ereignis nur bei aktivem Test |
| `--live-rundlauf` | Eine zeitlich begrenzte Testreihe mit r002 | lokal, Ereignis nur bei aktivem Test |
| `--ausrichtung-live` | Letzte Drehmeldung für phone oder tablet aus r005 lesen | lokal, Geräteabnahme offen |

`get_capabilities` meldet die Werkzeuge des gestarteten Servers. Ein Client kann die Auswahl weiter einschränken. Der Aufruf prüft weder eine Installation noch eine aktuelle Geräteverbindung.

### Verbindungsstatus lesen

Der Modus `--verbindungsstatus-live` bietet `get_capabilities`, `get_status` und `get_tool_status` an. Der Modus setzt eine passende r002-Referenzinstallation voraus und ist bislang mit einer künstlichen Gegenstelle geprüft. `get_status` (`{}` oder `{"series":1}`) fragt die lokale Kopplung ausdrücklich ab. Es gelten fünf Aufrufe je 60 Sekunden und mindestens fünf Sekunden Pause zwischen Aufrufen. Eine folgende Reihe muss ausdrücklich angefordert werden. `get_tool_status` (z. B. `{"tool":"get_status"}`) zeigt die letzte Beobachtung dieser Serversitzung mit Zeitstempel im Feld `evidence`. `currentConnection` bleibt bei dieser passiven Bewertung unbekannt. Für eine Verbindungsmessung ist ein eigener Statusaufruf nötig. Das Werkzeugangebot umfasst ausschließlich Lesezugriffe.

Ein Touch-Portal-Profil mit fehlender `events.dat` kann für die reine Statusabfrage verwendet werden. Der Client kontrolliert den stabilen Dateizustand, die Plugin-Referenzen und die Sitzung vor und nach der Health-Abfrage. Für Rundlauftests bleibt die Ereignisdatei erforderlich.

### Fachmodule ausprobieren

Für die drei Offline-Fachmodule den MCP-Client mit `mcp.cjs` und genau dem Startargument `--fachmodule-simulation` starten. Ein laufender Touch-Portal-Desktop ist dafür nicht erforderlich. Der Modus prüft ausschließlich fest vorgegebene synthetische Fälle.

| Werkzeug | Eingabe |
|---|---|
| `get_capabilities` | `{}` |
| `get_status`, `run_connection_test` | `{}` |
| `get_tool_status` | z. B. `{"tool":"get_status"}` |
| `get_page_state` | `scenario` aus `before-info`, `startup`, `assigned-change`, `unassigned-change`, `disconnected`, `reconnected` |
| `validate_page_package` | `scenario` aus `matching`, `missing`, `foreign`, `unknown`, `invalid-raster` |

Die Werkzeugbewertung zeigt das Angebot und die letzte ausdrücklich aufgerufene synthetische Verbindungsprobe derselben Serversitzung. Seitenmeldungen und Paketprüfergebnisse sind unabhängig davon. Die Seitenprüfung startet Python mit festen Argumenten für eigene temporäre Dateien. Der MCP-Host kann den Interpreter über seine Umgebungsvariable `FX_TP_PYTHON` festlegen. Standard ist `python`.

## Entwicklung

```powershell
$env:FX_TP_PYTHON = (Get-Command python).Source
npm test
python -B scripts/gesamt.py
```

Der zweite Befehl umfasst die Node-Tests, Archivvergleiche, Labor- und Browserprüfungen und isolierte Prozessläufe. Er benötigt einen Git-Klon und lokale Loopback-Verbindungen. Das Ergebnis steht bei Erfolg in `.build/gesamt.json`. Desktop und Geräte werden separat geprüft. Es erfolgen keine Installation und kein Zugriff auf Discord oder OBS.

[Projektstruktur](docs/struktur.de.md) · [Architektur und Prüfgrenzen](docs/architektur.de.md) · [Hintergrundaufträge](docs/auftraege.de.md) · [Änderungen](CHANGELOG.de.md) · [Planung](ROADMAP.de.md)
