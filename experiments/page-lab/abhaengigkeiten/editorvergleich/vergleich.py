"""Vergleicht synthetische S01-Dateien mit einem oder zwei getrennten Seitenexporten."""
import argparse
import json
from pathlib import Path
import re
import sys
from zipfile import BadZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from pruefen import (MAIN, compare_inventory, compare_list, read_events,
                     read_json, read_page_archive, read_pages, require, visible_tiles)


def main_button(page, title):
    buttons = [tile for tile in visible_tiles(page, title)
               if tile.get("T") == "Zurück zu Main"]
    action = {}
    if len(buttons) == 1:
        actions = buttons[0].get("A")
        if isinstance(actions, list) and len(actions) == 1 and isinstance(actions[0], dict):
            action = actions[0]
    direct = (action.get("kIEn") is True and action.get("KEY_TYPE") == MAIN["KEY_TYPE"]
              and action.get("KEY_PAGE_NAME") == MAIN["KEY_PAGE_NAME"])
    return dict(sichtbare_tasten=len(buttons), direkt=direct,
                ziel=action.get("KEY_PAGE_NAME"),
                zusatzfelder=sorted(set(action) - set(MAIN)))


def readout_references(pages):
    """Erfasst die einfachen aktiven S01-Wertbezüge in sichtbaren Anzeige-Tasten."""
    references = {}
    for title, page in pages.items():
        for tile in visible_tiles(page, title):
            events = tile.get("E")
            if not isinstance(events, list):
                continue
            for event in events:
                if (not isinstance(event, dict) or event.get("KEY_TYPE") != "AUTO_UPDATE_EVENT"
                        or event.get("kIEn") is not True):
                    continue
                label = event.get("kTxt")
                match = re.fullmatch(r"\$\{value:([^{}]+)\}", label) if isinstance(label, str) else None
                if match:
                    references.setdefault(match.group(1), []).append(
                        dict(seite=title, taste=tile.get("T", "")))
    return references


def value_action_references(pages):
    """Erfasst direkte aktive Wertzuweisungen an einfache Wert-IDs."""
    references = {}
    for title, page in pages.items():
        for tile in visible_tiles(page, title):
            actions = tile.get("A")
            if not isinstance(actions, list):
                continue
            for action in actions:
                if (not isinstance(action, dict) or action.get("KEY_TYPE") != "SET_CUSTOM_STATE_ACTION"
                        or action.get("kIEn") is not True):
                    continue
                target = action.get("kSI")
                if isinstance(target, str) and re.fullmatch(r"[^\s${}]+", target):
                    references.setdefault(target, []).append(dict(seite=title, taste=tile.get("T", "")))
    return references


def collect(paths):
    pages, values, packages, errors = {}, {}, [], []
    for path in paths:
        data = read_page_archive(path)
        require(all(isinstance(data[key], list) for key in ("pages", "values", "flows")),
                "TPZ2: Listenstruktur")
        package_pages, package_values = [], []
        for encoded in data["pages"]:
            page = json.loads(encoded)
            title = "\\" + page["KEY_TITLE"] + ".tml"
            require(title not in package_pages, f"TPZ2: doppeltes Seitenziel {title}")
            visible_tiles(page, title)
            package_pages.append(title)
            if title in pages:
                errors.append(f"Seitenziel in mehreren Exporten: {title}")
            else:
                pages[title] = page
        for value in data["values"]:
            key = value["STATE_ID"]
            require(key not in package_values, f"TPZ2: doppelte Wert-ID {key}")
            package_values.append(key)
            if key in values and values[key] != value:
                errors.append(f"Wertdefinition zwischen Exporten abweichend: {key}")
            else:
                values[key] = value
        packages.append(dict(datei=path.name, version=2, seiten=package_pages,
                             werte=package_values, flows=len(data["flows"])))
        if data["flows"]:
            errors.append(f"{path.name}: unerwartete Flows ({len(data['flows'])})")
    return pages, values, packages, errors


def analyze_value_dependencies(exports, expected_ids=None):
    """Untersucht die vier Verwendungsarten einfacher Wert-IDs in einer Lieferung.

    Das optionale Liefersoll ist eine Liste, ein Tupel oder eine Menge von
    Wert-IDs. Benutzte Werte ohne Definition werden unabhängig davon erfasst.
    Die Sollvollständigkeit betrifft ausschließlich das ausdrücklich angegebene
    Liefersoll. Andere Referenzarten und der Editorbestand bleiben ungeprüft.
    """
    require(len(exports) in (1, 2), "Ein oder zwei TPZ2-Exporte erforderlich")
    require(len(set(path.resolve() for path in exports)) == len(exports),
            "Derselbe Export darf nur einmal angegeben werden")
    pages, values, _, errors = collect(exports)
    require(not errors, "TPZ2: " + "; ".join(errors))
    require(all(isinstance(key, str) and key for key in values), "TPZ2: ungültige Wert-ID")
    if expected_ids is not None:
        require(isinstance(expected_ids, (list, tuple, set, frozenset))
                and all(isinstance(key, str) and key for key in expected_ids),
                "Liefersoll: Liste von Wert-IDs erforderlich")
    expected = set(expected_ids or ())
    readouts = readout_references(pages)
    actions = value_action_references(pages)
    used = set(readouts) | set(actions)
    defined = set(values)
    usage_types = {(True, False): "readout", (False, True): "aktion",
                   (True, True): "beide", (False, False): "unbenutzt"}
    inventory = {}
    for key in sorted(used | defined | expected):
        read_refs = readouts.get(key, [])
        action_refs = actions.get(key, [])
        usage = usage_types[bool(read_refs), bool(action_refs)]
        inventory[key] = dict(verwendung=usage, definition=key in defined,
                              readout=len(read_refs), aktion=len(action_refs),
                              readout_referenzen=read_refs, aktions_referenzen=action_refs)

    completeness = "ungeprüft" if expected_ids is None else (
        "unvollständig" if expected - defined else "vollständig")
    return dict(werte=inventory,
                fehlende_benutzte_definitionen=sorted(used - defined),
                fehlende_unbenutzte_solldefinitionen=sorted(expected - used - defined),
                sollvollstaendigkeit=completeness)


def compare(source, exports, event_path=None, expected_path=None):
    require(len(exports) in (1, 2), "Ein oder zwei TPZ2-Exporte erforderlich")
    require(len(set(path.resolve() for path in exports)) == len(exports),
            "Derselbe Export darf nur einmal angegeben werden")
    source_pages, source_values, _, source_errors = collect([source])
    titles, values, main_errors = read_pages(source)
    reference = read_json(HERE.parent / "soll.json")
    compare_list("Quellseitenziel", titles, reference["seiten"], source_errors)
    compare_list("Quellwert-ID", values, reference["werte"], source_errors)
    require(not source_errors and not main_errors, "Quelle entspricht nicht S01")

    pages, values, packages, errors = collect(exports)
    main = {}
    changed = {}
    for title, page in pages.items():
        main[title] = main_button(page, title)
        if not main[title]["direkt"]:
            errors.append(f"{title}: sichtbarer direkter Rückweg zu (main) fehlt")
        if title in source_pages:
            original = source_pages[title]
            if (page["KEY_ROWS"], page["KEY_COLUMNS"]) != (original["KEY_ROWS"], original["KEY_COLUMNS"]):
                errors.append(f"{title}: sichtbares Raster abweichend")
            fields = sorted(key for key in set(page) | set(original)
                            if key not in page or key not in original or page[key] != original[key])
            if fields:
                changed[title] = fields

    for key in sorted(set(values) & set(source_values)):
        if values[key] != source_values[key]:
            errors.append(f"Wertdefinition abweichend: {key}")

    references = readout_references(pages)
    missing_definitions = {}
    for key in sorted(set(references) - set(values)):
        missing_definitions[key] = references[key]
        errors.append(f"Readout-Wertdefinition fehlt im vorgelegten Export: {key}")

    expected = read_json(expected_path) if expected_path is not None else None
    require(expected_path is None or isinstance(expected, dict), "Soll: Datenstruktur")
    events = read_events(event_path) if event_path is not None else []
    # Der S01-Vertrag bewertet nur die vorgelegten Dateien. Editorbestand und Geräte
    # können daraus nicht abgeleitet werden, auch wenn ein TPE fehlt.
    report = compare_inventory(list(pages), list(values), errors, events, expected)
    structure_errors = list(errors)
    compare_list("Seitenziel", pages, source_pages, structure_errors)
    compare_list("Wert-ID", values, source_values, structure_errors)
    return dict(
        exporte=packages,
        main=main,
        readout=dict(referenzen=sum(len(entries) for entries in references.values()),
                     fehlende_definitionen=missing_definitions),
        struktur=dict(gleich=not structure_errors and not changed,
                      abweichungen=structure_errors, geaenderte_seitenfelder=changed),
        paket=report,
        editorbestand="ungeprüft",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("exports", type=Path, nargs="+")
    parser.add_argument("--tpe", type=Path)
    parser.add_argument("--soll", type=Path)
    args = parser.parse_args()
    try:
        result = compare(args.source, args.exports, args.tpe, args.soll)
    except (OSError, ValueError, BadZipFile, KeyError, TypeError) as error:
        parser.exit(2, f"Exportvergleich fehlgeschlagen: {error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["struktur"]["gleich"] and result["paket"]["status"] == "passend" else 1


if __name__ == "__main__":
    raise SystemExit(main())
