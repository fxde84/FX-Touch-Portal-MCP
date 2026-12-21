"""Lesender Vergleich eines r009-TPZ2-Exports mit dem Generator."""
import _pages
import argparse
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import BadZipFile, ZipFile, ZIP_DEFLATED

from tasten_r009 import archive


def unique_fields(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("Doppelter JSON-Schlüssel")
        obj[key] = value
    return obj


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique_fields)


def read_archive(raw):
    with ZipFile(BytesIO(raw)) as z:
        if sorted(z.namelist()) != ["data.json", "version.json"] or z.testzip() is not None:
            raise ValueError("Unerwartete Archiveinträge oder CRC-Fehler")
        version = decode(z.read("version.json"))
        data = decode(z.read("data.json"))
    if not isinstance(data, dict) or set(data) != {"pages", "values", "flows"}:
        raise ValueError("Unbekannte TPZ2-Datenstruktur")
    if not isinstance(data["pages"], list) or not all(isinstance(p, str) for p in data["pages"]):
        raise ValueError("Unbekannte Seitendarstellung")
    if not isinstance(data["values"], list) or not isinstance(data["flows"], list):
        raise ValueError("Werte oder Flows fehlen")
    data["pages"] = [decode(page) for page in data["pages"]]
    return {"version": version, **data}


def by_state_id(values):
    result = {}
    for value in values:
        if not isinstance(value, dict) or not isinstance(value.get("STATE_ID"), str):
            raise ValueError("Wert ohne gültige STATE_ID")
        key = value["STATE_ID"]
        if not key or key in result:
            raise ValueError("Leere oder doppelte STATE_ID")
        result[key] = value
    return result


def comparable(raw):
    result = read_archive(raw)
    # Werte sind über ihre IDs referenziert. Ihre Reihenfolge im Archiv
    # ist für diesen Strukturvergleich unerheblich.
    result["values"] = by_state_id(result["values"])
    return result


def differences(expected, actual, path=""):
    """Feldpfade statt Rohwerte aus dem Export melden."""
    location = path or "Wurzel"
    if type(expected) is not type(actual):
        return [f"{location}: Typ abweichend"]
    if isinstance(expected, dict):
        found = []
        for key in sorted(expected):
            child = f"{path}.{key}" if path else key
            if key not in actual:
                found.append(f"{child}: fehlt")
            else:
                found.extend(differences(expected[key], actual[key], child))
        extra = sorted(actual.keys() - expected.keys())
        if path == "values" and extra:
            found.append(f"{location}: {len(extra)} zusätzliche STATE_ID(s)")
        else:
            for key in extra:
                child = f"{path}.{key}" if path else key
                found.append(f"{child}: zusätzliches Feld")
        return found
    if isinstance(expected, list):
        found = []
        if len(expected) != len(actual):
            found.append(f"{location}: Anzahl abweichend")
        for index, (left, right) in enumerate(zip(expected, actual)):
            found.extend(differences(left, right, f"{path}[{index}]"))
        return found
    if expected != actual:
        return [f"{location}: Wert abweichend"]
    return []


def compare(raw):
    return differences(comparable(archive()), comparable(raw))


def synthetic_export(obj):
    """Andere ZIP- und JSON-Schreibweise, ohne Annahme über echte Exporte."""
    data = deepcopy(obj)
    version = data.pop("version")
    data["pages"] = [json.dumps(p, sort_keys=True) for p in data["pages"]]
    buf = BytesIO()
    with ZipFile(buf, "w", compression=ZIP_DEFLATED) as z:
        z.writestr("data.json", json.dumps(data, sort_keys=True, indent=2))
        z.writestr("version.json", json.dumps(version, indent=2))
    return buf.getvalue()


def self_test():
    raw = archive()
    original = read_archive(raw)
    if compare(raw):
        raise AssertionError("Generator muss mit sich selbst übereinstimmen")
    equivalent = deepcopy(original)
    equivalent["values"].reverse()
    repacked = synthetic_export(equivalent)
    if repacked == raw or compare(repacked):
        raise AssertionError("Andere Serialisierung muss strukturell übereinstimmen")

    changes = [
        (("pages", 0, "BUTTONS", 0, 0, "A", 0, "kSV"), "feste-id"),
        (("pages", 0, "BUTTONS", 0, 1, "A", 0, "kSV"), "05"),
        (("pages", 0, "BUTTONS", 0, 1, "A", 1, "KEY_STATE_TRUEFALSE"), True),
        (("pages", 0, "BUTTONS", 0, 1, "A", 2, "KEY_STATE_TRUEFALSE"), False),
        (("pages", 0, "BUTTONS", 0, 1, "A", 3, "KEY_START_COLOR"), 0),
        (("pages", 0, "BUTTONS", 0, 1, "A", 4, "kSV"), "Taste AUS"),
        (("pages", 0, "BUTTONS", 0, 1, "A", 6, "KEY_STATE_TRUEFALSE"), True),
        (("pages", 0, "BUTTONS", 0, 1, "A", 10, "kL", 0, "val"), "feste-id"),
        (("pages", 0, "BUTTONS", 0, 1, "A", 12, "kSI"), "_fx_drehung_r009_b"),
        (("pages", 0, "BUTTONS", 0, 2, "A", 0, "kSI"), "_fx_drehung_r009_ida"),
        (("pages", 0, "BUTTONS", 1, 0, "E", 0, "kIEn"), False),
        (("pages", 0, "BUTTONS", 3, 0, "A", 0, "kSV"), "andere-id"),
        (("pages", 0, "BUTTONS", 3, 1, "T"), ""),
        (("pages", 0, "BUTTONS", 3, 1, "COLS"), 1),
        (("pages", 0, "BUTTONS", 3, 1, "A", 0, "KEY_PAGE_NAME"), "\\Andere.tml"),
        (("pages", 0, "KEY_ROWS"), 3),
        (("values", 0, "STATE_DEFAULT_VALUE"), "belegt"),
    ]
    for path, replacement in changes:
        changed = deepcopy(original)
        target = changed
        for field in path[:-1]:
            target = target[field]
        target[path[-1]] = replacement
        if not compare(synthetic_export(changed)):
            raise AssertionError(f"Übersehene Abweichung: {path}")

    changed = deepcopy(original)
    actions = changed["pages"][0]["BUTTONS"][0][1]["A"]
    actions[3]["kiTF"] = False
    # Bei r008 beobachtet, für r009 noch nicht belegt.
    if not compare(synthetic_export(changed)):
        raise AssertionError("Unbewertetes Zusatzfeld darf nicht stillschweigend entfallen")
    del actions[3]["kiTF"]
    actions[0], actions[1] = actions[1], actions[0]
    if not compare(synthetic_export(changed)):
        raise AssertionError("Die Aktionsreihenfolge muss erhalten bleiben")

    changed = deepcopy(original)
    changed["values"].append(deepcopy(changed["values"][0]))
    try:
        compare(synthetic_export(changed))
    except ValueError:
        pass
    else:
        raise AssertionError("Doppelte STATE_ID muss abgewiesen werden")
    print(f"2 Gleichheitsfälle, {len(changes) + 2} Abweichungen und 1 ungültiges Paket erkannt")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", nargs="?", type=Path,
                        help="Separat erzeugte TPZ2-Datei; ohne Angabe synthetische Selbstprüfung")
    args = parser.parse_args()
    if args.export is None:
        self_test()
        return 0
    try:
        raw = args.export.read_bytes()
        found = compare(raw)
    except (OSError, ValueError, BadZipFile, RuntimeError) as error:
        print(f"Unlesbarer oder unbekannter Export ({type(error).__name__})")
        return 2
    print(f"SHA-256 {sha256(raw).hexdigest()}")
    if found:
        print("Strukturabweichungen (Bewertung offen):")
        for difference in found:
            print(difference)
        return 1
    print("Strukturgleich zum r009-Generator")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
