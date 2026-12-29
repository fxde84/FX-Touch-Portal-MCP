# Bildschirmausrichtung

[English](README.md)

| Ordner | Zweck |
|---|---|
| [src](src) | MCP-Dienst für simulierte und empfangene Meldungen, lokale Zuordnung |
| [pages](pages) | Generatoren für Testseiten, eingebettete HTML-Dateien und ältere Versuche |
| [events](events/README.de.md) | Zuordnung von Drehereignis, Instanz und Ausrichtung |
| [tests](tests) | MCP-Prozess, Ablaufzeit, Seitenmodelle, Archivprüfung und Browserlayout |

Die Revisionsnummern der Testseiten und der Brücke sind unabhängig. Die r008-Seiten arbeiten mit einem globalen nativen Ereignis. Die r009-Tastenprobe untersucht die Gerätequelle beim Drücken. Das Brückenarchiv r005 dient zur Beobachtung.

## Offline prüfen

Im Projektstamm mit installierten Entwicklungsabhängigkeiten ausführen.

```powershell
node modules/orientation/tests/test.cjs
node modules/orientation/tests/test_live.cjs
python -B modules/orientation/tests/test_instanz_r008.py
python -B modules/orientation/pages/tasten_r009.py
python -B modules/orientation/tests/test_tasten_r009.py
```

Der zweite Befehl startet den Lesemodus mit einer künstlichen lokalen Sitzung. Er greift auf keine installierte Instanz zu. Die generierten Seiten liegen unter `.build/orientation/`. Bei einer vorhandenen abweichenden Ausgabe bleibt die Datei erhalten.

Der optionale Test `python -B modules/orientation/tests/test_export_r008.py` benötigt die lokalen Originalexporte im Verzeichnis `.local/exports/orientation/export-r008/`. Er gehört nicht zum automatischen Prüflauf. Das ZIP enthält eine TPZ2-Datei, eine TPE-Datei und die Importanleitung. Die native Ereignisdatei muss getrennt von den Seiten importiert werden.

## Editorvergleich r009

Der Vergleich liest ein TPZ2 und den Generatorstand r009 im Speicher. Er gibt die Prüfsumme und abweichende Feldpfade aus. Die Archivdateien werden nicht geändert. Ohne Dateiangabe prüft er synthetische Gleichheits- und Abweichungsfälle. Nach Aufnahme der Datei in den versionierten Bestand führt der Laborlauf sie automatisch aus.

```powershell
python -B modules/orientation/tests/test_export_r009.py
python -B modules/orientation/tests/test_export_r009.py .build/orientation/FX-Tastenprobe-r009.tpz2
python -B modules/orientation/tests/test_export_r009.py .local/exports/orientation/FX-Tastenprobe-r009-Editor.tpz2
```

Die zweite Zeile verwendet das zuvor gebaute Generatorpaket. Die dritte benötigt einen tatsächlich gespeicherten Export aus einem isolierten Touch-Portal-Editor. Die Ergebnisse lauten 0 bei Strukturgleichheit, 1 bei Abweichungen und 2 bei unlesbarer oder unbekannter Datenstruktur.

Verglichen werden ZIP-Einträge und CRC, Version, alle Seitenfelder, Kachelpositionen, Aktions- und Ereignisfolgen einschließlich Aktivierungsfelder, alle sechs Werte anhand ihrer eindeutigen IDs sowie Flows. Zu den entscheidenden Feldern gehören

- die lokale Druckquelle beim Merken und Drücken und die Vergleiche der beiden Gerätekennungen
- der eigene native Buttonstatus, beide Statuszweige, ihre Titel und Farben sowie die Anzeige „Taste“
- die getrennten A/B-Speicher, ihre Anzeigen und die Rücksetzwerte
- Text, Position, Größe und direkte Zielaktion des Main-Knopfes.

ZIP-Kompression, Reihenfolge der ZIP-Einträge, JSON-Schreibweise, Reihenfolge der Objektschlüssel und Reihenfolge der nach IDs verglichenen Werte beeinflussen den Strukturvergleich nicht. Die Reihenfolge von Kacheln, Aktionen und Ereignissen bleibt erhalten. Abweichende Feldtypen, fehlende oder zusätzliche Felder sowie geänderte IDs werden gemeldet. Die bei r008 beobachteten vier zusätzlichen inaktiven Visualisierungsfelder und andere Editor-Zusatzfelder sind für r009 noch ungeprüft. Sie werden bei r009 nicht automatisch als gleichwertig eingestuft.

### Isolierter Editor-Test

1. Einen zugeteilten Gast mit getrenntem Testprofil und bekanntem Touch-Portal-Build verwenden. Einen Wiederherstellungspunkt für das Testprofil und dessen leeren Bestand sichern. Produktive Geräte und Profile ausschließen.
2. Generatorpaket und dessen Prüfsumme festhalten. Im Gasteditor importieren und den Importdialog, die Anzahl angelegter Seiten/Werte und sichtbare Kachelstruktur erfassen. Bei Konflikten den Versuch unterbrechen.
3. Die Seite im Editor öffnen. A merken, B merken, Taste 05, Leeren, die vier Anzeigefelder und „Zurück zu Main“ anhand ihrer Aktionen und Bindungen kontrollieren. Die Aktionen nur im Editor betrachten. Keine mobile Tastenausführung.
4. Die importierte Seite einschließlich ihrer sechs Werte als separate TPZ2 exportieren. Den Export mit dem Prüfer auswerten. Bei Abweichungen den Feldpfad und die tatsächliche Editor-Darstellung prüfen, bevor eine Normalisierung oder eine Quelländerung entschieden wird.
5. Den isolierten Testbestand einschließlich der neu angelegten Seite und Werte nach Abhängigkeitsprüfung entfernen bzw. den gesicherten Profilstand wiederherstellen und kontrollieren. Die Vorher-/Nachher-Prüfsummen und den bereinigten Vergleichsbefund lokal aufbewahren.

Ein erfolgreich abgeschlossener Editor-Test belegt den Desktop-Import und die erhaltene Struktur des Exports. Am Mobilgerät stehen weiterhin Druckquelle, Statuszweig, getrennte Speicher, sichtbare Anzeige je Gerät, Wiederöffnung und direkter Main-Rückweg unter realer Bedienung aus.
