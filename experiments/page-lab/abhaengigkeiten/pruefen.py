"""Liest TPZ2, optionale TPE und eine unabhängige S01-Sollvorgabe."""
import argparse
import json
from pathlib import Path
from zipfile import BadZipFile, ZipFile

MAX_FILE = 4_000_000
MAX_ARCHIVE = 8_000_000
MATRIX_SIZE = 15
MAIN = dict(KEY_TYPE="GOTO_PAGE_ACTION", kIEn=True, KEY_PAGE_NAME="\\(main).tml")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    require(path.stat().st_size <= MAX_FILE, f"Dateigrenze: {path.name}")
    return json.loads(path.read_bytes())


def visible_tiles(page, title):
    rows = page.get("KEY_ROWS")
    columns = page.get("KEY_COLUMNS")
    for field, size in (("KEY_ROWS", rows), ("KEY_COLUMNS", columns)):
        require(type(size) is int and 1 <= size <= MATRIX_SIZE,
                f"TPZ2: {title}: {field} muss eine Ganzzahl von 1 bis {MATRIX_SIZE} sein, gefunden {size!r}")

    grid = page.get("BUTTONS")
    require(isinstance(grid, list) and len(grid) == MATRIX_SIZE,
            f"TPZ2: {title}: BUTTONS muss {MATRIX_SIZE} Zeilen enthalten")
    for index, row in enumerate(grid, 1):
        require(isinstance(row, list) and len(row) == MATRIX_SIZE,
                f"TPZ2: {title}: BUTTONS Zeile {index} muss {MATRIX_SIZE} Spalten enthalten")
        require(all(isinstance(tile, dict) for tile in row),
                f"TPZ2: {title}: BUTTONS Zeile {index} enthält eine ungültige Rasterzelle")

    return [tile for row in grid[:rows] for tile in row[:columns] if tile]


def read_page_archive(path):
    require(path.stat().st_size <= MAX_FILE, f"Dateigrenze: {path.name}")
    with ZipFile(path) as archive:
        require(sorted(archive.namelist()) == ["data.json", "version.json"], "TPZ2: Dateiliste")
        require(sum(entry.file_size for entry in archive.infolist()) <= MAX_ARCHIVE, "TPZ2: Archivgrenze")
        require(archive.testzip() is None, "TPZ2: CRC")
        require(json.loads(archive.read("version.json")) == {"version": 2}, "TPZ2: Version")
        data = json.loads(archive.read("data.json"))
    require(set(data) == {"pages", "values", "flows"}, "TPZ2: Datenstruktur")
    return data


def read_pages(path):
    data = read_page_archive(path)
    pages = [json.loads(page) for page in data["pages"]]
    titles = ["\\" + page["KEY_TITLE"] + ".tml" for page in pages]
    values = [value["STATE_ID"] for value in data["values"]]
    require(len(titles) == len(set(titles)), "TPZ2: doppelte Seitenziele")
    require(len(values) == len(set(values)), "TPZ2: doppelte Wert-ID")
    main_errors = []
    for title, page in zip(titles, pages):
        visible = visible_tiles(page, title)
        if not any(tile.get("T") == "Zurück zu Main" and tile.get("A") == [MAIN]
                   for tile in visible):
            main_errors.append(f"{title}: sichtbarer direkter Rückweg zu (main) fehlt")
    return titles, values, main_errors


def read_events(path):
    data = read_json(path)
    require(set(data) == {"events", "states"}, "TPE: Datenstruktur")
    return [json.loads(event) for event in data["events"]]


def compare_list(label, actual, expected, errors):
    for item in sorted(set(expected) - set(actual)):
        errors.append(f"{label} fehlt: {item}")
    for item in sorted(set(actual) - set(expected)):
        errors.append(f"{label} unerwartet: {item}")


def compare_event(entry, expected, errors):
    event = entry["eventObject"]

    def compare(label, actual, wanted):
        if actual != wanted:
            errors.append(f"{label}: erwartet {wanted!r}, gefunden {actual!r}")

    compare("Ereignisname", event["name"], expected["name"])
    compare("Ereignis aktiv", event["isEnabled"], True)
    compare("Auslöser", event["event"], {"KEY_TYPE": expected["ausloeser"], "kIEn": True})
    flow = event["flow"]
    compare("Aktionsanzahl", len(flow), 7)
    if len(flow) != 7:
        return
    compare("Aktivierte Aktionen", [a.get("kIEn") for a in flow], [True] * 7)
    compare("Modusaktion", flow[0]["KEY_TYPE"], "SET_CUSTOM_STATE_ACTION")
    compare("Lokaler Modus", flow[0].get("kSI"), "$local{state01}")
    compare("Moduswert", flow[0].get("kSV"), "${value:" + expected["moduswert"] + "}")
    for index, direction in ((1, "1"), (4, "2")):
        condition, goto, end = flow[index:index + 3]
        label = "Orientation " + direction
        compare(label + " Bedingung", condition["KEY_TYPE"], "EXTENDED_IF_STATEMENT")
        compare(label + " Bedingungen",
                [(c.get("vari"), c.get("varc"), c.get("val"), c.get("cmp"), c.get("lc"))
                 for c in condition.get("kL", [])],
                [("$local{DeviceRotationOrientation}", "$local{DeviceRotationOrientation}", direction, 0, 1),
                 ("$local{state01}", "$local{state01}", "AUTO", 0, 0)])
        compare(label + " Navigation", goto["KEY_TYPE"], "GOTO_PAGE_ON_DEVICE_ACTION")
        compare(label + " Instanz", goto.get("kDI"), expected["instanz"])
        compare(label + " Seitenziel", goto.get("kPP"), expected["ziele"][direction])
        compare(label + " Ende", end["KEY_TYPE"], "LOGIC_IF_END_ACTION")


def compare_inventory(titles, values, errors, events, expected=None):
    errors = list(errors)
    names = [entry["name"] for entry in events]
    report = dict(seiten=titles, werte=values, ereignisse=names, abweichungen=errors)
    if expected is None:
        report.update(status="unbekannt", hinweis="Keine Sollvorgabe für globale Ereignisse")
        return report

    compare_list("Seitenziel", titles, expected["seiten"], errors)
    compare_list("Wert-ID", values, expected["werte"], errors)
    event = expected["ereignis"]
    compare_list("Ereignis", names, [event["name"]], errors)
    require(set(event["ziele"]) == {"1", "2"}, "Soll: Richtungszuordnung")
    require(set(event["ziele"].values()) == set(expected["seiten"]), "Soll: Seitenzuordnung")
    require(event["moduswert"] in expected["werte"], "Soll: Moduswert")
    if not events:
        status = "fehlend"
    elif event["name"] not in names:
        if len(events) == 1:
            compare_event(events[0], event, errors)
        status = "fremd"
    else:
        matches = [entry for entry in events if entry["name"] == event["name"]]
        if len(matches) != 1:
            errors.append(f"Ereignis mehrfach: {event['name']}")
        else:
            compare_event(matches[0], event, errors)
        status = "abweichend" if errors else "passend"
    report["status"] = status
    return report


def inspect(pages_path, event_path=None, expected_path=None):
    titles, values, errors = read_pages(pages_path)
    events = read_events(event_path) if event_path is not None else []
    expected = read_json(expected_path) if expected_path is not None else None
    require(expected_path is None or isinstance(expected, dict), "Soll: Datenstruktur")
    return compare_inventory(titles, values, errors, events, expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tpz2", type=Path)
    parser.add_argument("--tpe", type=Path)
    parser.add_argument("--soll", type=Path)
    args = parser.parse_args()
    try:
        report = inspect(args.tpz2, args.tpe, args.soll)
    except (OSError, ValueError, BadZipFile, KeyError, TypeError) as error:
        parser.exit(2, f"Dateiprüfung fehlgeschlagen: {error}\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "passend" else 1


if __name__ == "__main__":
    raise SystemExit(main())
