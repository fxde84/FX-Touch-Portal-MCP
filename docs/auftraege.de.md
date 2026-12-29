# Hintergrundaufträge in der Simulation

[English](auftraege.md)

Den MCP-Prozess mit `node mcp.cjs --jobs-simulation` starten. Alle Aufrufe eines Auftrags gehören in denselben Prozess.

| Werkzeug | Beispielargumente |
|---|---|
| `submit_job` | `{"jobId":"78eadf3d-1277-41e5-b6d6-5781f5629106","testId":"D01"}` |
| `get_job` | `{"jobId":"78eadf3d-1277-41e5-b6d6-5781f5629106"}` |
| `cancel_job` | `{"jobId":"78eadf3d-1277-41e5-b6d6-5781f5629106"}` |

Für jeden neuen Auftrag eine UUID v4 erzeugen. Das Beispiel D01 prüft simulierte Discord-Daten. Die verfügbaren Testnamen liefert `node cli.cjs --simulation list_profiles` im Feld `tests`.

Der erste Aufruf meldet `queued`. Während der Ausführung gilt `running`. Das Feld `ahead` nennt die Anzahl vorangestellter Aufträge. Abschlusszustände sind `completed`, `failed`, `cancelled` und `timeout`. Der Bericht eines ausgeführten Tests steht unter `result.report`.

- Ein Auftrag läuft zur Zeit. Das Zeitlimit von 15 Sekunden beginnt bei der Annahme und umfasst die Wartezeit.
- Maximal 16 Einträge einschließlich fertiger Ergebnisse. Ergebnisse bleiben fünf Minuten abrufbar. Ein Prozessende verwirft alle Einträge.
- Eine wiederholte Übermittlung derselben ID und Prüfung gibt den vorhandenen Stand zurück. Eine abweichende Prüfung mit derselben ID wird abgelehnt. Nach Ablauf der Aufbewahrung oder einem Neustart gilt diese Zusage nicht mehr.
- Nur feste Simulationstests sind zulässig. Es gibt keine freie Befehlsausführung, keine Wiederaufnahme nach einem Neustart und keine Änderungen an Touch Portal.
