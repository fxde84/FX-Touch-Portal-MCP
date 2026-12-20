# S01 · Abhängigkeiten von Seitenpaketen

Eine TPZ2 mit zwei Seiten und neun Werten bildet zusammen mit einer getrennten
TPE ein synthetisches Beispiel für die Auslieferungsstruktur der nativen
Instanznavigation r008. Die erwarteten Zuordnungen stehen unabhängig von den
erzeugten Dateien in [soll.json](soll.json). Die Seiten haben jeweils einen
sichtbaren Knopf „Zurück zu Main“ mit unmittelbarem Ziel `\(main).tml`.
Bei einer späteren Verwendung der Automatik wäre vor dem Verlassen Stop nötig.

## Lauf

Im Projektstamm mit Python 3.12 ausführen.

```powershell
python -B experiments/page-lab/abhaengigkeiten/test_abhaengigkeiten.py
python -B experiments/page-lab/abhaengigkeiten/beispiele.py
python -B experiments/page-lab/abhaengigkeiten/pruefen.py .build/page-lab/abhaengigkeiten/seiten.tpz2 --tpe .build/page-lab/abhaengigkeiten/passend.tpe --soll experiments/page-lab/abhaengigkeiten/soll.json
```

Der Generator benötigt ein noch nicht vorhandenes Ausgabeverzeichnis
`.build/page-lab/abhaengigkeiten`. Die Tests erzeugen jeweils frische Dateien
in temporären Verzeichnissen und räumen diese nach der Dateiprüfung auf.
Für die Gegenproben den TPE-Pfad weglassen, durch `fremd.tpe` ersetzen oder
die Option `--soll` weglassen.

| Dateien und Vorgabe | Erwarteter Status |
|---|---|
| Passende TPE und Soll | `passend` |
| Keine TPE, Soll vorhanden | `fehlend` mit Ereignisname |
| Fremde TPE und Soll | `fremd` mit fehlender und fremder Ereigniszuordnung |
| Keine Sollvorgabe | `unbekannt`, auch bei vorhandener TPE |

Der Status `abweichend` meldet weitere Abweichungen bei vorhandener
Ereignisidentität. Dazu gehören die Bindung an den Moduswert, der AUTO-Zweig,
die dynamische Instanz, beide Richtungsziele und die Rückwege. Das Ergebnis
enthält die gefundenen Seitenziele, Wert-IDs, Ereignisnamen und Abweichungen.
Die Rückgabewerte der Kommandozeile sind 0 für passend, 1 für alle übrigen
Statuswerte und 2 für einen Datei- oder Lesefehler.

## Geltungsbereich

Der Prüfer ist auf das synthetische S01-Dateiformat zugeschnitten. Er erwartet
die beiden JSON-Dateien der TPZ2 ohne Bildanhänge, Seiten im Wurzelordner und
das native Drehereignis mit dem sieben Aktionen umfassenden Aufbau des
Beispiels. Das gespeicherte Tastenraster muss 15 Zeilen mit jeweils 15
Objekten (einschließlich leerer Objekte) enthalten. Die sichtbaren Zeilen-
und Spaltenzahlen müssen Ganzzahlen von 1 bis 15 sein. Fehler der
Rasterstruktur führen zu Rückgabewert 2 mit Seitenzuordnung.
Aus dem Seitenpaket allein lässt sich der Bedarf an externen
globalen Ereignissen grundsätzlich nicht als vollständig bestimmen.

Die Dateien sind Laborbeispiele für einen strukturellen Vergleich. Das
vollständige Touch-Portal-Dateiformat, ein Import, die Ausführung der
Aktionsfolge und die Wirkung auf Geräten liegen außerhalb des Prüfumfangs.
