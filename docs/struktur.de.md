# Projektstruktur

[English](struktur.md)

## Wo gehört eine Änderung hin?

| Bereich | Inhalt und Einstieg |
|---|---|
| [apps](../apps) | Startlogik für MCP-Server und CLI sowie Quellstand des Touch-Portal-Plugins. Die öffentlichen Startdateien `mcp.cjs` und `cli.cjs` bleiben im Stamm. |
| [packages](../packages) | Stdio-Transport, Werkzeugkatalog und lokaler Client für die r002-Verbindung |
| [modules](../modules) | Verbindungsprüfung, Auftragsverwaltung und [Bildschirmausrichtung](../modules/orientation/README.de.md) |
| [integrations](../integrations) | Feste Prüfungen für Discord, Medien und OBS. Registrierung in [simulation/registry.cjs](../simulation/registry.cjs). |
| [simulation](../simulation) | Synthetische Gegenstelle, Profilauswahl, Berichte und allgemeiner Simulationsdienst |
| [experiments](../experiments) | Fokus und Rundläufe unter `background`, Anzeige und WebView unter `display`, Halteversuche unter `hold-signals`, Editor und Seitenmodelle unter `page-lab` |
| [tests](../tests) | Gemeinsame Vertrags-, Transport- und Integrationstests. Spezialisierte Tests stehen beim jeweiligen Modul oder Experiment. |
| [tools/verification](../tools/verification) | Paketbau, Vergleich und isolierte Prüfverfahren. [scripts/gesamt.py](../scripts/gesamt.py) bleibt der gemeinsame Einstieg. |
| [references](../references) | Historische r002- und r003-Quellen mit ihren ursprünglichen internen Pfaden. Ausgewählte Vergleichsdaten stehen unter `evidence/`. |
| [docs](.) | Aktuelle Dokumentation der Software und Prüfgrenzen |

## Ablage und Prüfung

- Neue Quelltexte und Tests neben dem verantwortlichen Modul ablegen. Für eine neue Revision bewährte Dateien und Referenzwerte erhalten.
- Ausgaben liegen unter `.build/`. Die Bereiche `orientation/`, `display/`, `hold-signals/` und `page-lab/` trennen die erzeugten Dateien. Originalexporte, lokale Konfigurationen und Sicherungen gehören außerhalb der versionierten Quellen und außerhalb dieses Arbeitsverzeichnisses für Builds.
- Je Arbeitskopie `npm ci --ignore-scripts --no-audit --no-fund` im Projektstamm ausführen. Für kleine Änderungen zuerst die betreffenden Tests starten. Vor der Übernahme `python -B scripts/gesamt.py` ausführen. Der Laborlauf kopiert mit Git erfasste Quellen in eine temporäre Umgebung. Neue Dateien vor der Gesamtprüfung gezielt in den Index aufnehmen.
- Die Gesamtprüfung umfasst auch die [Werkzeugstatusauswertung](../modules/connection/tool-status.cjs), das [Seitenmeldungsmodell](../experiments/background/seitenstand/README.de.md) und die [Paketabhängigkeitsprüfung](../experiments/page-lab/abhaengigkeiten/README.de.md). Eine gemeinsame Offline-Prüfung prüft deren jeweilige Verträge und Gültigkeitsgrenzen mit dem bestehenden simulierten MCP-Server.
- Für einen zusätzlichen PC-Vergleich `python -B tools/verification/pc-pruefung.py --check` verwenden. Der exakte Archivvergleich benötigt den historischen Windows-Node-Pfad und die passende Laufzeit. Den zwölfminütigen Test mit `node tools/verification/dauerlauf.cjs --simulation` separat ausführen. Währenddessen in derselben Arbeitskopie keine weiteren Simulationen starten.
- Getrennte Arbeitskopien haben eigene Abhängigkeiten und Buildverzeichnisse. Eine lokale Touch-Portal-Installation und angeschlossene Geräte werden weiterhin gemeinsam genutzt. Tests mit Auswirkungen auf die Installation nacheinander durchführen.

## Prüf- und Experimentanleitungen

- [Seitenstand aus API-10-Meldungen](../experiments/background/seitenstand/README.de.md)
- [iPhone-WebView-Speicher](../experiments/display/hg09-speicher.de.md)
- [Befristeter Speicherleser](../experiments/display/hg09-speicher-leser.de.md)
- [Abhängigkeiten von Seitenpaketen](../experiments/page-lab/abhaengigkeiten/README.de.md)
- [Windows-Editorvergleich](../experiments/page-lab/abhaengigkeiten/editorvergleich/README.de.md)
- [Bildschirmausrichtung](../modules/orientation/README.de.md)
- [Drehereignisse](../modules/orientation/events/README.de.md)
