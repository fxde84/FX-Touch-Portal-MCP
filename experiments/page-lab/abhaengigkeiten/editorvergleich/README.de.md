# S03 · Import und Export im Windows-Editor

[English](README.md)

Ziel ist der Abgleich der synthetischen S01-Paketprüfung mit einem
eigenständigen Touch-Portal-Testprofil. Der Vergleich untersucht zwei Seiten,
neun Werte, die Zuordnung eines getrennten globalen Ereignisses und beide
direkten Main-Rückwege.

## Dateien vorbereiten

Im Projektstamm mit Python 3.12 ausführen.

```powershell
python -B experiments/page-lab/abhaengigkeiten/editorvergleich/vorbereiten.py
python -B experiments/page-lab/abhaengigkeiten/editorvergleich/vorbereiten.py --gastpaket
python -B experiments/page-lab/abhaengigkeiten/editorvergleich/test_vergleich.py
```

Die Quellen stehen anschließend unter `.build/page-lab/s03/quelle/`.
`manifest.json` enthält SHA-256 und Größe von TPZ2, beiden TPE-Dateien
und Sollvorgabe sowie die vier S01-Prüfergebnisse. Das ZIP
`.build/page-lab/s03/s03-gast.zip` enthält diese Quellen und den
eigenständig lauffähigen Python-Vergleich samt seinem S01-Prüfer und
einer eigenen Prüfsummenliste. Vorhandene Ausgaben werden erhalten.

## Gast vorbereiten

1. In einem getrennten Testgast beginnen. Zielgast,
   laufenden lokalen Desktop und freien Schreibzugriff,
   installierte Touch-Portal-Version, Gast-Profil und getrennte Installation
   prüfen. Physische Geräte bleiben getrennt. Bestehende Seiten, Werte und
   globale Ereignisse sowie `(main)` im Editor inventarisieren.
2. Die S01-Namen und Wert-IDs müssen frei sein. Bei Kollision das betroffene
   Testprofil zunächst klären. Keine vorhandenen Inhalte überschreiben.
   Vor Änderungen einen eigenen Prüfpunkt des zugeteilten Gasts sichern und
   bestätigen. Der Ausgangsstand des Editors und die spätere Rückkehr zu
   diesem Bestand werden festgehalten.
3. Das Gast-ZIP gezielt per Host-zu-Gast-Dateiübertragung in einen neuen
   lokalen Arbeitsordner kopieren, beispielsweise
   `C:\Temp\S03\`. Die Gastdienstschnittstelle anschließend in
   ihren vorherigen Zustand zurückversetzen. SHA-256 der ZIP-Datei und der
   enthaltenen Dateien gegen die Hostreferenz prüfen.

Beispiel für die Entpackung und Prüfung in der Gast-PowerShell.

```powershell
Set-Location C:\Temp\S03
Get-FileHash -LiteralPath .\s03-gast.zip -Algorithm SHA256
Expand-Archive -LiteralPath .\s03-gast.zip -DestinationPath .\arbeit
Set-Location .\arbeit
$manifest = Get-Content -LiteralPath .\gast-manifest.json -Raw | ConvertFrom-Json
foreach ($file in $manifest.dateien.PSObject.Properties) {
    $item = Get-Item -LiteralPath $file.Name
    $hash = (Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash
    if ($item.Length -ne $file.Value.bytes -or $hash -ne $file.Value.sha256) {
        throw "Gastdatei weicht ab: $($file.Name)"
    }
}
New-Item -ItemType Directory -Path .\ausgabe | Out-Null
```

## Prüfablauf im Touch-Portal-Editor

Alle Belege stammen aus dem zugeteilten Testprofil. Die bekannten
Importwege von r008 sind der Einstieg. Falls der Editor eine Option
anders bezeichnet, den tatsächlich sichtbaren Ablauf dokumentieren.
Auf beiden Seiten bleibt der Modus auf Stop beziehungsweise `Start`
als gespeicherter Nicht-AUTO-Wert. Die native Drehung wird hier
ausschließlich als gespeicherte Editorzuordnung untersucht.

| Schritt | Aktion und sichtbarer Nachweis |
|---|---|
| 1 · Ausgangslage | Version, aktuelles Testprofil, sichtbarer Main-Bestand, Seitenliste, Werteliste und ungefilterte Ereignisliste erfassen. Beide S01-Seiten, neun IDs und die beiden S01-Ereignisnamen müssen vorher fehlen. |
| 2 · Seitenimport | Seiten → Zahnrad → Seite importieren, nur `quelle/seiten.tpz2`. Importvorschau und tatsächlichen Bestand getrennt erfassen. Beide Seiten und alle neun Werte müssen danach anhand ihrer Namen oder IDs identifizierbar sein. |
| 3 · Main-Knöpfe | Je Seite sichtbares Raster und Beschriftung „Zurück zu Main“ prüfen. Im Tasten-Editor die gespeicherte Aktion `Go To Page` mit direktem Ziel `(main)` kontrollieren. Kein Tastendruck auf einem Gerät erforderlich. |
| 4 · Fehlendes TPE | Ereignisliste unmittelbar nach dem Seitenimport abgleichen. Nur wenn die ungekürzte Liste oder die eindeutige Suche den erwarteten Namen zuverlässig ausschließt, den fehlenden Eintrag im Editor als belegt melden. |
| 5 · Seitenexport | Beide eigenen S01-Seiten einschließlich verfügbarer eigener Werte per TPZ2 exportieren. Wenn der Editor nur einzeln exportiert, je eine TPZ2. Exportdateinamen unter `ausgabe/` dokumentieren. Eine vollständige Auswahl oder der tatsächliche Einzelexport muss aus dem Dialog hervorgehen. |
| 6 · Fremdes TPE | Events → Plus → Event importieren, `quelle/fremd.tpe`. Die Reaktion des Editors festhalten. Wird das Ereignis angelegt, nur dessen Namen, Moduswert und beide Zielzuordnungen prüfen und es gesondert als TPE exportieren. Fehlende fremde Ziele oder Werte dürfen sichtbar beanstandet werden. Danach ausschließlich den eigenen fremden Eventeintrag deaktivieren und entfernen, sofern vorhanden. |
| 7 · Passendes TPE | `quelle/passend.tpe` über denselben Importweg übernehmen. Im Editor Name, Auslöser `When Device Rotates`, Moduswert, AUTO-Bedingungen, Richtung 1 → Hoch, 2 → Quer und `Instance Name` aus derselben Drehmeldung kontrollieren. Soweit sichtbar sieben Aktionen abgleichen; kein Event auslösen. Separat als TPE exportieren, solange sein gespeicherter Zustand dem Import entspricht. |
| 8 · Vergleich | Den Dateivergleich auf den tatsächlichen Seitenexporten und je belegbar exportierter TPE ausführen. Nach dem Ereignisimport Seiten-/Wertestand erneut prüfen. Bei abweichendem oder unklarem Bestand die betreffenden Seiten nochmals exportieren. Fehlende Exportmöglichkeit bleibt ein offener Nachweis. |
| 9 · Ohne Soll | Dieselben vorliegenden Dateien nochmals ohne `--soll` vergleichen. Der Dateiprüfer muss die Vollständigkeit des globalen Ereignisses als unbekannt kennzeichnen. Eine Editoranzeige ohne belastbare Zuordnung belegt ebenfalls keine Vollständigkeit. |

Die fremde TPE verweist absichtlich auf andere Ziele und einen anderen
Moduswert. Ob sie vom Editor angenommen, verändert oder abgelehnt wird,
ist ein eigener Befund. Keine fehlenden Fremdseiten oder Fremdwerte
nachbauen, um einen Import zu erzwingen.

## Dateivergleich im Gast

Ein gemeinsamer Seitenexport, beispielsweise `ausgabe/seiten.tpz2`:

```powershell
python -I -B -X utf8 .\pruefer\editorvergleich\vergleich.py .\quelle\seiten.tpz2 .\ausgabe\seiten.tpz2 --tpe .\ausgabe\passend-editor.tpe --soll .\quelle\soll.json
```

Bei zwei getrennten Exporten die zweite TPZ2 als weiteres Positionsargument
angeben. Für die fehlende Ereignisdatei `--tpe` weglassen. Für die fremde
Zuordnung das tatsächlich exportierte `fremd-editor.tpe` angeben, soweit
vorhanden. Für den Fall ohne Sollvorgabe `--soll` weglassen.

Der Vergleich liest die konkrete S01-TPZ2-Struktur (ZIP mit Version 2 und
`data.json`; Wurzelordner, gespeicherte 15×15-Matrix). Er erfasst die
Seiten und Wertdefinitionen über ein oder zwei Exporte, wobei gleiche
Werte aus beiden Einzelexporten zusammengeführt und widersprüchliche
Definitionen gemeldet werden. Er überprüft Raster und direkte Main-Aktion,
vergleicht Wertdefinitionen und meldet veränderte Seitenfelder. Zusätzliche
Felder in der Main-Aktion werden ausgewiesen. Für die Ereignisdatei wird
der S01-Vergleich einschließlich Mode-, Richtungs- und Instanzzuordnung
wiederverwendet.

Das Ergebnis enthält `struktur`, den `paket`-Bericht mit S01-Status,
beide `main`-Befunde, die aktiven einfachen Readout-Wertbezüge im Feld
`readout` sowie `editorbestand: ungeprüft`. Fehlende Wertdefinitionen für
diese Referenzen sind mit Seite und Taste ausgewiesen. Bei zwei Exporten
gilt der zusammengeführte Dateibestand. Der Strukturvergleich
meldet auch normalisierte oder zusätzliche Seitenfelder als Veränderung,
während der direkte Main-Befund die bekannten erforderlichen Felder prüft.
Weitere Auswirkungen solcher Veränderungen müssen anhand des Editors
gesondert beurteilt werden. Rückgabewert 0 bedeutet gleiche Exportstruktur
und passenden S01-Bericht. Rückgabewert 1 bedeutet einen anderen Befund
oder unbekannte Vollständigkeit; 2 einen Datei- oder Strukturlesefehler.
Eine andere ZIP-Struktur muss gesondert untersucht werden.

### Geprüfter Exportfall

Im getrennten Testprofil von Touch Portal 4.7 Build 2 waren nach dem
Import beide Seiten und alle neun Werte im Editor vorhanden. Der
gemeinsame Seitenexport mit aktivierter Werte-Option enthielt lediglich
die Definition des Moduswerts. Die acht einfachen Readout-Referenzen je
Seite waren weiterhin enthalten. Beide direkten Main-Aktionen stimmten
inhaltlich mit der Quelle überein. Seiten-IDs und zusätzliche Tastenfelder
änderten sich. Der bisherige Prüfer meldete die acht fehlenden Wert-IDs;
eine synthetische Gegenprobe prüft nun zusätzlich die erhaltenen
Referenzen und fehlenden Definitionen im vorgelegten Export.

Die kostenlose Edition zeigte beim Import und beim Seitenraster
Pro-Hinweise. Der Menüpunkt zum Eventimport verlangte Pro bereits vor der
Dateiauswahl. Die eigentliche TPE-Übernahme und deren Export bleiben offen.
Ein Vergleich mit freigeschaltetem Editor ist erforderlich, um den
Einfluss der Edition auf den Seitenexport zu bestimmen. Die Ursache des
Wertverlusts bleibt ungeklärt.

## Belege und Rückweg

Pro Fall den tatsächlichen Editorbestand (Name/Zuordnung sichtbar,
Abwesenheit zuverlässig geprüft, Ablehnung oder unklar), die erhaltenen
synthetischen Exportdateien und ihre SHA-256-Summen sowie den Bericht der
Dateiprüfung getrennt erfassen. Aussagen zur Gerätewirkung bleiben offen.

Nach den Prüfungen die eigenen S01-Ereignisse deaktivieren und entfernen,
danach beide eigenen Seiten und die neun eigenen Werte nach Abgleich auf
weitere Referenzen entfernen. Vergleich mit dem ursprünglichen Editorbestand
einschließlich `(main)`. Falls eine Entfernung unklar ist oder der
ursprüngliche Bestand abweicht, den betroffenen Schritt stoppen und den
zuvor vereinbarten Prüfpunkt als Rückweg verwenden, solange keine weitere
Gastarbeit davon betroffen ist. Die eigenen synthetischen Ausgaben können
für die Prüfung im getrennten Gast-Arbeitsordner erhalten bleiben.
Abschließend den wiederhergestellten Desktop und freien Schreibzugriff
bestätigen.

## Wertlieferung separat offline prüfen

```powershell
python -X utf8 -B experiments/page-lab/abhaengigkeiten/editorvergleich/wertlieferung.py export.tpz2 --soll wert-ids.json
python -X utf8 -B experiments/page-lab/abhaengigkeiten/editorvergleich/test_wertlieferung.py
```

Ein zweiter TPZ2-Dateipfad ergänzt dieselbe Lieferung. Die optionale
Soll-Datei enthält unabhängig festgelegte Wert-IDs als JSON-Liste, zum
Beispiel `["_fx_s01_01", "_fx_s01_02"]`. Die Ausgabe enthält die erkannten
Readout- und direkten Wertaktionsreferenzen sowie fehlende Definitionen
benutzter Werte und fehlende Definitionen ausdrücklich erwarteter unbenutzter
Werte. Ohne Soll bleibt die Sollvollständigkeit ungeprüft. Ein ausdrücklich
leeres Soll ist zulässig.

Exit 0 bestätigt ein vollständiges explizites Soll ohne erkannte fehlende
benutzte Definitionen. Exit 1 meldet eine erkannte Lücke oder ein ungeprüftes
Soll, Exit 2 einen Eingabe- oder Archivfehler. Globale Ereignisse, weitere
Referenzarten und der Editorbestand bleiben ungeprüft.
