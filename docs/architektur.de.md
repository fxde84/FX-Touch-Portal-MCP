# Architektur und Prüfgrenzen

[English](architektur.md)

## Vom Werkzeug zur Gegenstelle

1. Der Client startet [mcp.cjs](../mcp.cjs) mit genau einem Betriebsmodus. Die [Modusauswahl](../apps/mcp-server/index.cjs) entscheidet, welche Module verfügbar sind. Der Standardaufruf ohne Modus wird abgelehnt.
2. [stdio](../packages/protocol/stdio.cjs) übernimmt Werkzeugliste, Aufrufe, Abbruch und Prozessende. Die beiden Seitenlabore nutzen denselben Transport mit eigenen Simulationen.
3. Das jeweilige [Fachmodul](../modules) prüft seine festen Eingabefelder. In der Simulation sind nur registrierte Adapter und benannte Prüfungen zulässig. [Die CLI](../apps/cli/index.cjs) arbeitet ausschließlich mit der allgemeinen Simulation.
4. Der [Verbindungsdienst](../modules/connection/service.cjs) nutzt die lokale r002-Prüfung. Der [lokale Client](../packages/bridge/client.cjs) prüft Sitzung und Referenzdateien. Der [Paketbau](../tools/verification/pruefen.py) übernimmt die Quellen aus [apps/touch-portal-plugin](../apps/touch-portal-plugin) und behält den internen Paketpfad `fxtest/`, die Komponenten-ID und die Profilverträge bei.

## Fachmodule im Simulationsmodus

Der zusätzliche Modus `--fachmodule-simulation` nutzt einen eigenen [Dienst](../modules/fachmodule/service.cjs) mit dem gemeinsamen Werkzeugkatalog. `get_capabilities` erzeugt keine Gegenstelle. Der synthetische Verbindungsdienst wird erst bei `get_status` oder `run_connection_test` geöffnet. Der zuletzt beobachtete Probeaufruf wird pro Serversitzung gespeichert. `get_tool_status` bewertet den tatsächlichen Katalog mit [evaluateTool](../modules/connection/tool-status.cjs) und meldet das Ergebnis in `assessment`. `evidence` enthält den Namen und die Empfangszeit der zuletzt beobachteten Probe oder `null`. Die Zeit beschreibt eine Beobachtung in der Vergangenheit.

Die Modi und Ergebnisse sind über `source: simulation`, `mode: fachmodule-simulation` und `receivedAt` gekennzeichnet. Bei einer erfolgreichen Verbindungsprobe wird `valid: true` ausdrücklich gesetzt. Seitenmeldungen und Paketstatus verändern die beobachtete Verbindungsprobe nicht.

- [Seitenmeldungen](../experiments/background/seitenstand/mcp.cjs) erzeugen für jedes der sechs Szenarien ein neues Modell. Editor und sichtbare Geräteanzeige bleiben unbekannt.
- [Paketabhängigkeiten](../experiments/page-lab/abhaengigkeiten/mcp.cjs) verwenden fünf synthetische Szenarien und einen lokalen Python-Interpreter. Die Ausführung ist auf zehn Sekunden und 16 KiB Prozessausgabe begrenzt. Abbruch und Abschluss bereinigen die temporären Dateien. Die Werkzeugargumente beschreiben ausschließlich das Szenario.
- Ein belegter Dienst lehnt weitere Ausführungen mit `busy` ab. Der Werkzeugkatalog kann weiterhin gelesen werden. Abbruch oder Ende der Serversitzung beendet laufende Ausführungen und gibt die Gegenstelle frei.

## Rein lesender Verbindungsstatus

[Der Dienst](../modules/connection/read-status.cjs) für `--verbindungsstatus-live` verwendet den bestehenden r002-Hostdienst mit dem festen Profil `health`. Ausschließlich `get_status` kann die Statusabfrage anstoßen. Der Dienst übernimmt begrenzte Antwortfelder, Fehlercodes und die Reihenbegrenzung des Hostdienstes. Referenz- und Sitzungsprüfung bleiben Bestandteil des lokalen Clients. Die Angaben `manifest: 2` und `api: 10` stammen aus dem r002-Referenzvertrag. Die tatsächliche SDK-Version des Desktops bleibt ungeprüft. Nach einem Verbindungsfehler wird die Abfrage im laufenden Dienst beendet.

Der lokale Health-Client prüft vor und nach jeder Abfrage die drei r002-Referenzdateien, die Sitzung und den Zustand der Ereignisdatei. Ein existierender regulärer Dateiinhalt einschließlich einer leeren Datei wird mit SHA-256 erfasst. Eine tatsächlich fehlende `events.dat` in einem vorhandenen Profilordner ist ein eigener zulässiger Ausgangszustand. Zugriffsfehler, ungültige Dateitypen und Zustandswechsel führen zum Verbindungsfehler. Der Bindungsfingerprint über die Messreihen einer Serversitzung enthält diesen Dateizustand und die Sitzung. Eine neue Serversitzung kann einen neuen gültigen Ausgangszustand aufnehmen. Zwischen den punktuellen Vergleichen vollständig rückgängig gemachte Änderungen sind nicht erkennbar. Für die Rundlaufpfade gilt weiterhin die bestehende Ereignisdateivoraussetzung.

`get_tool_status` verwendet den tatsächlich angebotenen Werkzeugkatalog und die letzte in dieser Serversitzung beobachtete Antwort. `assessment.connection` beschreibt diese vergangene Beobachtung, `evidence` kennzeichnet sie mit Zeitpunkt und `scope: historical`. Der aktuelle Verbindungszustand (`currentConnection`) bleibt ohne neue Abfrage unbekannt. Eine beobachtete fehlgeschlagene Statusabfrage ersetzt einen vorherigen positiven Befund. Ein Leerlauf, eine Abweisung aufgrund von Eingabe oder Ratenbegrenzung sowie die Werkzeugerkennung lösen keine neue Messung aus. Kopplungsantworten belegen die lokale Brücke, die Gerätewirkung bleibt separat zu prüfen.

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
  In beiden Live-Modi beschreibt `dispatch` diesen Aufruf. Bei `not-sent` endete der Ping vor dem Schreiben auf den Socket oder r002 wies ihn vor der Ereignisauslösung ausdrücklich mit `busy` ab. Bei `unknown` wurde das Schreiben versucht und eine bestätigte Antwort fehlt, etwa bei Verlust, Fristüberschreitung oder fehlgeschlagener Nachprüfung. Einen unklaren Aufruf nicht wiederholen. `confirmed` setzt eine passende fristgerechte Antwort und erfolgreiche Nachprüfungen voraus. Damit ist der Rundlauf bestätigt. Die Anzahl der Ereignisauslösungen erfordert einen eigenen Nachweis.
- Im Hostmodus ist bei beiden Aufrufen optional `series` zulässig. Die Zählung beginnt bei 1. Beide Werkzeuge teilen sich das Limit von fünf Aufrufen je 60 Sekunden und die Pause von fünf Sekunden nach jeder Antwort.
- Nach einer Umstellung den MCP-Prozess neu starten. Für eine rein lesende Einbindung nur `get_capabilities` und `get_status` zulassen.

## Prüfung des Rundlaufs

Beim Desktop-Test erreichten fünf Anfragen über Codex die installierte Brücke r002. Alle fünf lieferten `roundtrip: passed`. Der Nutzer konnte weiter tippen und die Maus bedienen. Die sichtbare Telefonseite blieb erhalten. Der Test erfasste das bestehende Rundlaufereignis. Für den separaten Zählertest sind vor und nach dem Ereignis unabhängige Messungen nötig, um genau eine Erhöhung nachzuweisen.

Im Offline-Transporttest sendete ein eigener lokaler Prozess 384 festgelegte Nutzbytes über stdout. Der Empfänger prüfte sechs aufeinanderfolgende Abschnitte mit insgesamt 750 Byte einschließlich der Antwortfelder. Er verglich die dekodierten Bytes mit einer unabhängig erzeugten Referenz, bestätigte das Prozessende und einen leeren Windows-Job und legte erst dann die Zieldatei exklusiv an. Vor dem Entfernen prüfte er Dateiidentität und Inhalt. Anschließend bestätigte er den leeren Elternordner.

Alle 22 Gegenfälle blieben gesperrt. Ein bereits vorhandenes Ziel und ein zwischen Prüfung und Schreibversuch entstandenes Ziel behielten ihre Identität und ihren Inhalt. Eine verspätete Antwort löste keinen Schreibvorgang aus. Der Empfänger erzeugte die Abschnittspositionen und Abschlussmarkierungen lokal. Für den Gasttransport stehen unabhängige Nachweise dieser Felder, des Prozessendes und des Verhaltens bei Zeitüberschreitung aus.

## Prüfbereiche

Die Tests unter `tests/` prüfen Verträge und Transport. Die [Experimente](../experiments) enthalten Versuche zu Anzeige, Fokus, Haltesignalen und Seitenaufbau. Das [Drehungsmodul](../modules/orientation) trennt Dienst, Seitengeneratoren, Ereignisse und Prüfungen. Ältere Skripte für direkte Desktop-Aufrufe sind kein Teil des automatischen Live-Betriebs. Die Gesamtprüfung nutzt ausgewählte Offline-Einstiege und erstellt Seitenarchive in einer temporären Kopie. Originalexporte und Geräteabnahmen sind separat erforderlich.

Neue Touch-Portal-Seiten benötigen in beiden Ausrichtungen eine sichtbare Taste „Zurück zu Main“ mit direktem Ziel `(main)`.
