# HG09 · Befristeter Speicherproben-Leser

[English](hg09-speicher-leser.md)

Der Leser ergänzt die [Speicherprobe](hg09-speicher.de.md) um einen eigenen HTTP-Dienst. Er verwendet den vorhandenen Dokument-Handler. Der MCP-Host und die Farb-/Symbolprobe verwenden diesen Dienst nicht.

## Lokal prüfen

Im Projektstamm ausführen.

```powershell
node --test experiments/display/test_hg09_storage_reader.cjs
node experiments/display/test_hg09_storage.cjs
```

Die erste Prüfung verwendet ausschließlich separat gestartete, wieder geschlossene Loopback-Instanzen. Der Chrome-Test ruft das Dokument wirklich über Loopback ab und sperrt alle anderen Seitenanfragen. Die zweite Prüfung fängt alle Browseranfragen ab. Beide Prüfungen verwenden künstliche Daten. Chrome behandelt Loopback als sicheren Kontext. Ob das iPhone-WebView eine Testmarke über privates HTTP erhält und behält, bleibt separat zu prüfen.

## Bindung und Lebensdauer

| Adresse | Port |
|---|---|
| 127.0.0.1 | Vom Betriebssystem je Testinstanz vergeben |
| Explizite IPv4-Adresse aus 10/8, 172.16/12 oder 192.168/16 | 48180 |

Die Adresse muss lokal bindbar sein. Sobald die Instanz bereit ist, bleiben Host, Port und zufälliger Pfad bis zu ihrem Ende gleich. Der Dienst verwendet keine Wildcard-Adresse. Er nimmt ausschließlich GET ohne Nutzdaten am exakten Host und Pfad an. Er erzeugt keine Netzwerkfreigabe. Die Abrufzahl erfasst angenommene Dokumentanfragen einschließlich PC-Selbstabrufen. Sie enthält keine Gerätezuordnung und dient nicht als Sichtnachweis.

Die Laufzeit beträgt höchstens 45 Minuten. Nach Ablauf, Abbruch oder Ende werden der Listener und offene Verbindungen geschlossen. Die Phasensteuerung ist im lokalen Node-Prozess verfügbar. Der HTTP-Dienst bietet dafür keinen Endpunkt.

## Lokale Bedienung bei einem freigegebenen Versuch

Vor der Geräteprobe den vorhandenen Versuchsplan und die freigegebene Umgebung verwenden. Die Sitzungssteuerung wird ausdrücklich mit der vorgesehenen lokalen IPv4-Adresse gestartet, zum Beispiel für eine getrennte Loopback-Kontrolle:

```powershell
node experiments/display/hg09_storage_session.cjs 127.0.0.1
```

Sie meldet `BEREIT` und wartet auf Eingaben im lokalen Terminal.

| Eingabe | Zweck |
|---|---|
| `adresse` | Einmalig die lokale Versuchsadresse abrufen |
| `anzahl` | Angenommene Dokumentabrufe zählen |
| `loeschen` | Das folgende Dokument zur Bereinigung vorbereiten |
| `lesen` | Nach einem angenommenen Bereinigungsabruf zur Lesekontrolle wechseln |
| `ende` | Die Sitzung schließen |

Die Adresse nur lokal verwenden. Es werden weder Anfragen noch wechselnde Markierungen protokolliert. Vor dem Geräteversuch eine getrennte Kontrollinstanz schließen und eine neue Instanz starten. Der erste gültige Dokumentabruf verbraucht die Schreibphase. Bei der späteren Probe die erste sichtbare Anzeige `SETZEN #1` verlangen und nach jedem Phasenwechsel die sichtbaren Felder ablesen. Ein angenommener Bereinigungsabruf belegt nur, dass der Leser das Dokument bereitgestellt hat. Zum Bereinigungsnachweis müssen `LÖSCHEN` und danach `LESEN` mit `LEER` in den zuvor nutzbaren Speichern sichtbar sein.

Bei Ablauf, Abbruch oder unerwartetem Verlust der Sitzung kann eine bedeutungslose Testmarke im Browser zurückbleiben. Die Bereinigung in einem nicht mehr erreichbaren früheren Fenster bleibt ungeklärt. Vor dem regulären Ende die Lesekontrolle abwarten, die ursprüngliche WebView-Adresse wiederherstellen und prüfen. Anschließend den Dienst schließen und den Port kontrollieren.
