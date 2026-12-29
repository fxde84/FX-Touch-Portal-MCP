# HG09 · Speicherprobe im iPhone-WebView

[English](hg09-speicher.md)

Ziel ist die Wiedererkennung einer bedeutungslosen Testmarke im gleichen WebView. Die Probe speichert keine Gerätekennung, Anmeldedaten oder Schlüssel. Sie sendet keine Messwerte zurück. Die Anzeige wird am iPhone abgelesen.

## Einordnung

Die [Touch-Portal-Anleitung](https://www.touch-portal.com/blog/post/tutorials/create-your-first-webview.php) beschreibt Startadresse und Navigation, ohne eine Speicherfrist zuzusichern. [Apple](https://developer.apple.com/documentation/webkit/wkwebviewconfiguration/websitedatastore) unterstützt dauerhafte und flüchtige Datenspeicher. Welche Konfiguration diese App verwendet, ist offen. Die frühere Tablet-Probe r003 meldete flüchtige Werte. Sie ersetzt keine iPhone-Probe über HTTP.

| Feld | Aussage |
|---|---|
| Lokal | [localStorage](https://developer.mozilla.org/en-US/docs/Web/API/Web_Storage_API) ist ein Kandidat für einen unkritischen Zuordnungshinweis. |
| Sitzung | sessionStorage dient als Vergleich innerhalb desselben Fensters. |
| DB | IndexedDB ist ein Kandidat für strukturierte Daten und später für ein [CryptoKey-Objekt](https://www.w3.org/TR/webcrypto-2/). Hier wird nur Text geprüft. |
| Sicher | Zeigt den Browserwert isSecureContext. Für die private HTTP-Adresse ist NEIN zu erwarten. |
| Crypto | Prüft nur die Verfügbarkeit von [crypto.subtle](https://developer.mozilla.org/en-US/docs/Web/API/Crypto/subtle). Die Unterstützung einzelner Algorithmen bleibt offen. |

[WebKit kann Websitedaten entfernen](https://webkit.org/blog/14403/updates-to-storage-policy/). Eine gefundene Marke genügt daher weder als alleiniger Nachweis für eine Gerätebindung noch als Garantie dauerhafter Verfügbarkeit. Bei fehlender Bindung bleibt die Steuerung gesperrt. Ein Schlüsseltest erfordert einen getrennten Versuch mit vertrauenswürdigem HTTPS und stabiler Adresse. Keine privaten Schlüssel als Text in Webspeichern ablegen.

## Offline nachstellen

Im Projektstamm `node experiments/display/test_hg09_storage.cjs` starten. Chrome erhält die Dokumente über abgefangene Anfragen. Es gibt keinen Netzwerkdienst. Der Kontrollwechsel zu HTTPS oder einem anderen Port prüft getrennte Speicherbereiche. Ein neuer Tab und ein isolierter Browserkontext sind Modelle. Ein iOS-App-Neustart ist damit nicht geprüft.

## Ablauf für einen späteren Geräteversuch

Vorher mit der Gerätekoordination und dem Nutzer abstimmen. Nur das iPhone an der regulären Installation verwenden. Bei unklarer Trennung abbrechen. Keine neue Touch-Portal-Seite anlegen. Originaladresse der bestehenden Webprobe lokal prüfen und für den Rückweg festhalten.

1. Einen separaten befristeten Leser wie bei HG09 an genau einer privaten PC-Adresse vorbereiten. Den [Handler](hg09_storage_handler.cjs) einmal mit Host einschließlich Port und einem zufälligen Pfad aus Schrägstrich und 32 kleinen Hexzeichen erzeugen. Nur `handle` an den lokalen Leser übergeben. Laufzeit maximal 45 Minuten. Keine Rohprotokolle. Vorprüfungen mit einer separaten Instanz durchführen, da der erste erfolgreiche GET die Schreibphase verbraucht.
2. Adresse einmalig im vorhandenen WebView setzen. Host, Port, Protokoll und Pfad für den gesamten Versuch beibehalten. Je Schritt genau eine Aktion ausführen und die Rückmeldung abwarten. Die erste Anzeige muss SETZEN #1 zeigen. Fehlt diese oder gibt es unerwartete Abrufe, keine erfolgreiche Speicherung ableiten und zur Bereinigung gehen.
3. Im WebView auf „Neu laden“ tippen. LESEN mit höherer Nummer erwarten. Auf die endgültige DB-Anzeige warten. Bei unveränderter Nummer ist kein frischer Abruf belegt.
4. Nur am iPhone manuell die Webprobe verlassen und wieder öffnen. Nummer und Felder erfassen. Falls das Dokument fortbesteht, zusätzlich gezielt neu laden und getrennt protokollieren.
5. Nach Absprache nur die iPhone-App vollständig beenden, neu starten und dieselbe Webprobe öffnen. Leser und Adresse unverändert lassen. Ergebnisse erneut erfassen. Ein Treffer belegt nur diesen Neustart.
6. Zur Bereinigung lokal `remove()` setzen und neu laden. LÖSCHEN mit LEER für die vorher nutzbaren Speicher abwarten. Anschließend `verify()` setzen und erneut laden. LESEN muss LEER bestätigen. Bei FEHLER, BLOCK, ZEIT oder FREMD bleibt die Bereinigung ungeklärt. Keine fremden Daten oder kompletten Website-Speicher löschen.
7. Ursprüngliche Adresse wiederherstellen und kontrollieren. Leser beenden und geschlossenen Port prüfen. Auch beim Abbruch so verfahren. Bei vorzeitigem Prozessverlust kann eine inhaltslose Testmarke zurückbleiben.

| Beobachtung | Nummer | Lokal | Sitzung | DB | Sicher | Crypto |
|---|---|---|---|---|---|---|
| Setzen | | | | | | |
| Neu laden | | | | | | |
| Wieder öffnen | | | | | | |
| App-Neustart | | | | | | |
| Löschen | | | | | | |
| Lesekontrolle | | | | | | |

OK bedeutet, dass die erwartete Marke gelesen wurde. LEER bedeutet, dass sie fehlt. FREMD zeigt abweichende Daten an. FEHLER, BLOCK und ZEIT erlauben keine Aussage zur Haltbarkeit. Abrufzähler, sichtbare Anzeige und PC-Bedienung getrennt dokumentieren.
