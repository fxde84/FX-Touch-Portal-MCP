# Seitenstand aus API-10-Meldungen

[English](README.md)

W01 · Isoliertes Lesemodell für synthetische Nachrichten im Arbeitsspeicher. Node.js 24.22.1, Projektversion 0.5.0, Ausgangsstand `8a77063`.

## Quellen und Aussagegrenzen

- `info` kann bei der Kopplung einen relativen Seitenpfad mit Dateiendung für das Hauptgerät und eine Liste für Nebengeräte mit `tpDeviceId` liefern. Die Pfade können beim Start von Touch Portal leer sein. Die Herstellerdokumentation ordnet die Seitenpfade API 9 zu. [Kopplung](https://www.touch-portal.com/api/index.php?section=communication_setup_connection)
- `broadcast` mit `event: pageChange` meldet optional den Zielnamen, ab API 8 den vorherigen Namen und ab API 9 die Geräte-ID der Mehrgerätefunktion. Die Meldung enthält keinen vollständigen Seitenpfad. [Broadcast](https://www.touch-portal.com/api/index.php?section=communication_listen_broadcast)
- [r002-Referenz](../../../references/r002/referenz/r002-entry.json) und [r002-Kern](../../../references/r002/fxtest/core.cjs) sind der Ausgangspunkt für API 10. Der Kern setzt nach `info` seine Bereitschaft und verarbeitet anschließend die vorgesehenen Aktionsantworten. Eine Weitergabe der Seitenfelder oder ein Auswerter für `pageChange` fehlt dort. Auch im [aktuellen Kern](../../../apps/touch-portal-plugin/fxtest/core.cjs) fehlt diese Verarbeitung.
- Die frühere [HG01/HG02-Prüfung](../../display/probe.py) vergleicht bei einem Nebengerät die Kennung aus `info` mit `deviceId` im Broadcast. Für das Hauptgerät benötigt sie eine separat bestätigte Zuordnung. Der anschließende Pfadvergleich stammt aus einer neuen Kopplungsantwort.

## Modell und Gültigkeit

`createModel()` aus [modell.cjs](modell.cjs) erzeugt den Leser. `start()` eröffnet eine neue Modellverbindung und liefert deren `receive(message)` sowie `disconnect()`. Eingaben sind bereits dekodierte synthetische JSON-Objekte. `read()` liefert eine unabhängige Kopie des derzeitigen Modellstands. Die Prüfung umfasst die simulierte Nachrichtenannahme und Zuordnung. Ein echter Transport samt Kopplungsprüfung ist ein eigener Arbeitsschritt.

| Angabe | Bedeutung |
| --- | --- |
| `connection` | `awaiting-info` wartet auf die Kopplungsantwort, `paired` hat sie erhalten, `disconnected` ist getrennt. Dies sind Modellzustände. |
| `infoPath` | Pfadwert und Herkunft aus dem jeweiligen `info`-Feld. `last-info-report` bedeutet die letzte Pfadmeldung ohne bisher beobachteten zugeordneten oder unzugeordneten Wechsel. `superseded` markiert sie nach zugeordnetem Wechsel als überholt. `uncertain` folgt einem möglicherweise betroffenen Wechsel ohne Zuordnung. `unknown` mit Grund markiert fehlende, ungültige oder im Versuch unbekannte Werte. |
| `info.secondary` | `reported-list`, `reported-empty`, `missing` oder `invalid-or-over-limit`. Ein leeres Array ist eine leere Meldeliste zu diesem Zeitpunkt. Die tatsächliche Geräteanzahl bleibt separat zu belegen. |
| `latestChange` | Letzter empfangener Seitenwechsel in dieser Modellverbindung mit optionalem Ziel- und Vorgängernamen und Zuordnungsstatus. `received-in-connection` bezeichnet nur den Empfang. |
| `lastAssignedChange` | Letzte eindeutig zugeordnete Wechselmeldung einer Nebengeräterolle. Nach einem unzugeordneten Wechsel wird ihre Gültigkeit auf `uncertain` gesetzt. |
| `association` | Hauptgeräte-ID fehlt in der dokumentierten Kopplungsantwort. Eine Sekundärzuordnung gelingt nur bei genau einem passenden `tpDeviceId` in der gemeldeten Liste und vorhandenen IDs aller ihrer Einträge. Fehlende, unpassende oder doppelte IDs ergeben einen benannten Grund und `role: null`. |
| `editor`, `display` | Jeweils `unknown`. Eigenständige Beobachtungen wären für Editorinhalt und sichtbare Geräteanzeige erforderlich. |

Alle `secondary-N`-Rollen beziehen sich ausschließlich auf die Reihenfolge der aktuellen `info`-Liste. Es gibt keine Umdeutung eines Geräts mit unbekannter ID zum Hauptgerät. Weder der Name einer Seite noch Gerätename, IP oder gleichlautender Pfad legen die Gerätezuordnung fest. Auch verschiedene Ordner können gleichnamige Seiten enthalten.

Für die Simulation sind vier Pfade und drei Seitennamen fest zugelassen. Andere Werte ergeben `unknown`. Acht Nebengeräteeinträge und 128 Zeichen je ID sind Modellgrenzen, aus denen sich keine API-Grenze ableiten lässt. Die IDs dienen nur dem Vergleich im Arbeitsspeicher. Die Ausgabe enthält Rollen und Ergebnis der Zuordnung, keine Geräte-IDs oder sonstigen Zusatzfelder. Die Beispiele verwenden ausschließlich synthetische Angaben.

Bei einer unzugeordneten Meldung können alle zuvor beobachteten Rollen betroffen sein. Deshalb werden ihre bisher verwendbaren Meldungsstände unsicher. Bei einem zugeordneten Wechsel bleibt der alte Pfad als überholter Herkunftsbeleg innerhalb dieser Verbindung erhalten. Der neue Seitenname gibt keinen Ersatzpfad her. Eine leere Zielmeldung bleibt auch bei erfolgreicher Gerätezuordnung unbekannt.

Bei `disconnect()`, `closePlugin`, explizit verweigerter Kopplung oder unerwartet wiederholtem `info` löscht das Modell sämtliche Werte und die Zuordnungen. Eine neue Verbindung beginnt ebenfalls ohne Altwerte. Die Modellentscheidung bei wiederholtem `info` ist konservativ, da die Versuchsschnittstelle genau eine Startantwort erwartet. Verspätete Handler einer ersetzten Verbindung werden verworfen. Bereits an Aufrufer ausgegebene Kopien sind historische Momentaufnahmen und müssen für eine aktuelle Abfrage neu gelesen werden.

**Gültigkeitsgrenze:** Auch `last-info-report` und `latest-assigned-report` sind nur empfangene Meldungen. Bei aktiv bleibender Kopplung fehlen dem Modell eine unabhängige Geräteverbindungsprüfung, eine Garantie der Vollständigkeit des Meldungsstroms und ein Senderzeitpunkt oder eine Sendersequenz für den Seitenwechsel. Verzögerungen innerhalb derselben Verbindung, der Verlust einzelner Nachrichten und die tatsächliche Gerätewirkung bleiben offen.

## Reproduzierbare Simulation

Im Projektstamm ausführen:

```powershell
node --test experiments/background/seitenstand/test.cjs
```

Der Test enthält Nachrichten und prüfbare Sollwerte. Es ist kein Dienst zum Ausführen der Simulation erforderlich.

| Fälle | Geprüftes Ergebnis am 20.12.2026 |
| --- | --- |
| 1–4 · Start | Vor `info` unbekannt, leere Pfade und fehlende Liste bleiben unterscheidbar, bekannte Pfade tragen Herkunft, gleichnamige Seiten aus zwei Ordnern bleiben getrennt. |
| 5–7 · Zuordenbare Wechsel | Je eine getrennte Sekundärrolle, bisheriger Pfad überholt, zuletzt gemeldeter Name separat, fehlender Name bleibt unbekannt. |
| 8–12 · Fehlende oder mehrdeutige Zuordnung | Unzugeordnet bei fehlender oder unbekannter ID, doppelter ID und unvollständiger ID-Liste. Fehlerhafte und übergroße Listen erlauben keine vermeintliche Zuordnung. Betroffene Rollen werden unsicher. |
| 13–14 · Eingabegrenzen | Unbekannte Testwerte erhalten den Status `unknown`, Zusatzfelder werden ausgelassen und andere Nachrichten ignoriert. |
| 15–18 · Ende und Wiederaufnahme | Abbruch und `closePlugin` löschen den Stand. Alte Handler bleiben nach Neuverbindung wirkungslos. Abgelehntes bzw. wiederholtes `info` beendet den Stand. Ausgegebene Kopien verändern den Leser nicht. |

**18 von 18 Tests bestanden.** Die Prüfergebnisse betreffen ausschließlich die Simulation. Quellen- und Dateiprüfung erfolgten an den Referenzen und am Quellstand. Desktop und Geräte sind in W01 ungeprüft.

## MCP-Leseadapter

[mcp.cjs](mcp.cjs) stellt den Werkzeugdescriptor `get_page_state` und die Funktion `call(args, signal)` für den Simulationsmodus bereit. Das einzige Argument ist `scenario` mit einem der sechs festen Werte. Jeder Aufruf erzeugt ein unabhängiges Seitenmeldungsmodell.

| Szenario | Synthetischer Ablauf |
| --- | --- |
| `before-info` | Verbindungsbeginn und Seitenwechsel vor der Kopplungsantwort |
| `startup` | Kopplungsantwort mit leerem Startpfad und leerer Nebengeräteliste |
| `assigned-change` | Zwei Nebengeräterollen, eindeutige Wechselmeldung für die erste Rolle |
| `unassigned-change` | Wechselmeldung ohne Geräte-ID, dadurch unsichere Pfadmeldungen |
| `disconnected` | Zuordenbarer Seitenwechsel mit anschließendem Verbindungsabbruch |
| `reconnected` | Neue Kopplungsantwort nach Abbruch, verspätete Meldungen der alten Verbindung werden verworfen |

Der Adapter liefert bei erfolgreicher Szenarioauswertung `{valid: true, scenario, state}`. Die Zustandsdaten enthalten ausschließlich die festgelegten synthetischen Testpfade, Namen und Rollen. Ein erfolgreich ausgewertetes Szenario kann eine getrennte Verbindung oder unbekannte Gerätezuordnung enthalten. Ungültige Eingaben liefern `{valid: false, error: 'invalid-input'}`, ein bereits abgebrochenes Signal liefert `{valid: false, error: 'cancelled'}`.

Der Adapter arbeitet synchron im Speicher. Der gemeinsame MCP-Server ergänzt den Antwortumschlag mit Quelle, Modus und Empfangszeit.

```powershell
node --test experiments/background/seitenstand/test.cjs experiments/background/seitenstand/mcp.test.cjs
```

Die lokale Adapterprüfung umfasst alle sechs Szenarien, den Werkzeugdescriptor, ungültige Argumente, Abbruch und unabhängige Aufrufe. Die Prüfung umfasst den Modell- und Adapteraufruf. Der gemeinsame MCP-Transport wird separat geprüft.

## Späterer Windows-Vergleich (Plan)

1. Im vorgesehenen Testbereich die tatsächliche Plugin-Revision, API und Desktopversion sowie Ausgangsseiten, Bindungen und Rückweg erfassen. Beobachtungspfad und Kopplung vorab prüfen. Die r002-Referenz liefert die Seitenfelder derzeit nicht an MCP weiter. Eine mögliche Erweiterung benötigt eine separate Schnittstellenprüfung.
2. Kaltstart mit möglicherweise leeren `info`-Feldern und Start des Lesers bei laufendem Touch Portal vergleichen. Gemeldete Pfade mit einem unabhängigen, freigegebenen Vergleich in Windows abgleichen. Editoransicht, gespeicherte Seite und Geräteanzeige jeweils eigenständig erfassen. Die Zuordnung zum Hauptgerät anhand einer separat bestätigten Bindung prüfen.
3. In einem vereinbarten Versuch je Gerät einen genau definierten Seitenwechsel beobachten. Ausgangs- und Zielname, ID-Treffer, unabhängige Folgelesung und sichtbaren Wechsel samt unverändertem zweitem Gerät vergleichen. Bei unklarer Zuordnung oder widersprüchlicher Meldung den betroffenen Versuch abbrechen. Plugin-Verbindungsabbruch und einzelnes getrenntes Mobilgerät gesondert untersuchen.
4. Vor, während und nach den Lesevorgängen Fokus in einem Testfenster passiv abtasten. Als Grundlage dient [fokus.py](../fokus.py) mit `GetGUIThreadInfo`, Aktivfenster und Fokusfenster. Je vier Sekunden Vor- und Nachlauf verwenden, die Anzahl abweichender Stichproben, Ausfälle und maximale Messlücke erfassen. Abtastziel 20 ms, Lücken über 100 ms gelten im vorhandenen Vergleich als unzureichend. Zusätzlich die Bedienbarkeit beim Tippen und bei Mausbewegungen getrennt bestätigen lassen. Die vergleichende Messung kann nur die beobachteten Zeitpunkte belegen.
5. Testleser beenden und die vereinbarten Ausgangsseiten und Verbindungen bestätigen. Bei einer neu angelegten Testseite muss „Zurück zu Main“ sichtbar direkt zu `(main)` führen. Ergebnis als bereinigte Rollen und feste Statuswerte erfassen. Rohkennungen, private Pfade und Fensterinhalte sind dafür entbehrlich.

Der Windows-Vergleich ist hier beschrieben und noch nicht ausgeführt.

## Rückweg

Das Modell wird von keiner regulären Startdatei geladen. Der Rückbau besteht bei Bedarf im Entfernen dieses isolierten Versuchsverzeichnisses. Die Tests erzeugen keine dauerhaften Zustandsdaten.

Der isolierte Adapter lässt sich vor der Serveranbindung durch Entfernen von `mcp.cjs` und `mcp.test.cjs` sowie dem zugehörigen Dokumentationsabschnitt zurückbauen. Das Seitenmeldungsmodell bleibt dabei verfügbar.
