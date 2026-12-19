# Architektur und Prüfgrenzen

## Vom Werkzeug zur Gegenstelle

1. Der Client startet [mcp.cjs](../mcp.cjs) mit genau einem Betriebsmodus. Die [Modusauswahl](../apps/mcp-server/index.cjs) entscheidet, welche Module verfügbar sind. Der Standardaufruf ohne Modus wird abgelehnt.
2. [stdio](../packages/protocol/stdio.cjs) übernimmt Werkzeugliste, Aufrufe, Abbruch und Prozessende. Die beiden Seitenlabore nutzen denselben Transport mit eigenen Simulationen.
3. Das jeweilige [Fachmodul](../modules) prüft seine festen Eingabefelder. In der Simulation sind nur registrierte Adapter und benannte Prüfungen zulässig. [Die CLI](../apps/cli/index.cjs) arbeitet ausschließlich mit der allgemeinen Simulation.
4. Der [Verbindungsdienst](../modules/connection/service.cjs) nutzt die lokale r002-Prüfung. Der [lokale Client](../packages/bridge/client.cjs) prüft Sitzung und Referenzdateien. Der [Paketbau](../tools/verification/pruefen.py) übernimmt die Quellen aus [apps/touch-portal-plugin](../apps/touch-portal-plugin) und behält den internen Paketpfad `fxtest/`, die Komponenten-ID und die Profilverträge bei.

## Kompatibilität

| Komponente | Stand | Aussage |
|---|---|---|
| Server und CLI | 0.5.0 | Softwareversion aus package.json |
| Lokaler Rundlauf | r002, Manifest 2, API 10 | Erwartet die exakte Referenzinstallation einschließlich eingerichtetem Ereignis und aktiver Sitzung |
| Vergleichsarchiv | r003 | Historische Quellen unter [references/r003](../references/r003) |
| Simulationsmodell | r004 | Synthetische Daten für das bisherige Profilmodell |
| Drehungsarchiv | r005, Manifest 3, API 10 | Zusätzliche Aktion für Ausrichtung, isoliert geprüft |

Die Pakete verwenden dieselbe Plugin-ID. Ein Wechsel kann eine bestehende Einrichtung ersetzen. Kein Archiv aus dem Prüflauf wird automatisch installiert. Die Referenzen enthalten Windows-Startbefehle. Ein anderer Node-Pfad kann den Pakethash ändern. Der Bericht weist den r002-Vergleich separat aus.

## Wechsel von 0.4.0

- `get_status({})` liest die Kopplung. Das frühere Feld `roundtrip` wird abgewiesen.
- `run_connection_test({})` löst im r002-Betrieb das Ereignis „FX Rundlauf“ aus. Berechtigungen dafür getrennt konfigurieren.
- Im Hostmodus ist bei beiden Aufrufen optional `series` zulässig. Die Zählung beginnt bei 1. Beide Werkzeuge teilen sich das Limit von fünf Aufrufen je 60 Sekunden und die Pause von fünf Sekunden nach jeder Antwort.
- Nach einer Umstellung den MCP-Prozess neu starten. Für eine rein lesende Einbindung nur `get_capabilities` und `get_status` zulassen.

## Prüfbereiche

Die Tests unter `tests/` prüfen Verträge und Transport. Die [Experimente](../experiments) enthalten Versuche zu Anzeige, Fokus, Haltesignalen und Seitenaufbau. Das [Drehungsmodul](../modules/orientation) trennt Dienst, Seitengeneratoren, Ereignisse und Prüfungen. Ältere Skripte für direkte Desktop-Aufrufe sind kein Teil des automatischen Live-Betriebs. Die Gesamtprüfung nutzt ausgewählte Offline-Einstiege und erstellt Seitenarchive in einer temporären Kopie. Originalexporte und Geräteabnahmen sind separat erforderlich.

Neue Touch-Portal-Seiten benötigen in beiden Ausrichtungen eine sichtbare Taste „Zurück zu Main“ mit direktem Ziel `(main)`.
