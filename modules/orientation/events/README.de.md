# Drehereignis und Gerätequelle

[English](README.md)

Die native Navigation und die Meldung an die Brücke haben getrennte Aufgaben.

| Quelle | Verwendung |
|---|---|
| `When Device Rotates` | Im selben Ereignis `Instance Name` und `Orientation` erfassen. Bei r008 verwendet die gerätespezifische Navigation die auslösende Instanz. |
| `Orientation` | `1` bezeichnet Hochformat und `2` Querformat. Der Empfänger behandelt andere Angaben als unbekannt. |
| `OnPressedDeviceId` | Kennung aus dem Tastendruck bei r009. Eine Gleichheit mit dem Instanznamen ist nicht belegt. |

Der [Beobachter](../../../apps/touch-portal-plugin/fxtest/orientation.cjs) des r005-Prüfarchivs erwartet die Aktion `de.fxde84.fxtest.orientation.observe` mit genau zwei Feldern für Instanz und Ausrichtung. Die Zuordnung zu `phone` und `tablet` ist sitzungsgebunden. Eine Meldung läuft nach drei Sekunden ab. Der Leseweg löst keinen Seitenwechsel aus.

Der isolierte Test belegt die Verarbeitung künstlicher Meldungen. Die Übergabe aus dem Windows-Ereignis an das installierte Plugin und die Geräteanzeige sind eigene Prüfschritte.
