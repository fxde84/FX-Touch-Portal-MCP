# Bildschirmausrichtung

| Ordner | Zweck |
|---|---|
| [src](src) | MCP-Dienst für simulierte und empfangene Meldungen, lokale Zuordnung |
| [pages](pages) | Generatoren für Testseiten, eingebettete HTML-Dateien und ältere Versuche |
| [events](events/README.md) | Zuordnung von Drehereignis, Instanz und Ausrichtung |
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
