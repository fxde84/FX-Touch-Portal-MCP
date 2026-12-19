"""Fester Vertrag für das Laborpaket. Keine allgemeine TPZ2- oder Geräteausführung."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from zipfile import ZipFile

from bauen import ARCHIVE, HERE, archive

ROOT = HERE.parents[2]
REPORT = ROOT / "references/evidence/testseite-r001/offline.json"
COUNTER = "_fxlab_ab_r001_count"
DISPLAY = "${value:_fxlab_ab_r001_count}"
NAME = "FX Labor AB r001 Zaehler"
VALUE = {"STATE_ID": COUNTER, "STATE_PRETTY_NAME": NAME, "kT": 1,
         "kiP": 0, "STATE_COLOR": "#32d7bd", "STATE_DEFAULT_VALUE": "0"}
TARGETS = {f"\\FX Labor AB r001 {letter}.tml": letter for letter in "AB"}
PRESS, RESET, BACK = ("A", 1, 0), ("A", 1, 2), ("B", 1, 1)


def check(valid, reason):
    if not valid:
        raise ValueError(reason)


def unique(items):
    result = {}
    for key, value in items:
        check(key not in result, "duplicate-key")
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique)


def same(a, b):
    # JSON-Bool und Ganzzahl auch in verschachtelten Feldern unterscheiden.
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def unpack(blob):
    check(len(blob) <= 32768, "size")
    with ZipFile(BytesIO(blob)) as package:
        check(package.namelist() == ["version.json", "data.json"], "members")
        check(sum(m.file_size for m in package.infolist()) <= 32768, "expanded-size")
        check(same(parse(package.read("version.json")), {"version": 2}), "version")
        data = parse(package.read("data.json"))
    check(set(data) == {"pages", "values", "flows"} and data["flows"] == [], "flows")
    check(same(data["values"], [VALUE]), "counter")
    check(len(data["pages"]) == 2, "pages")
    return [parse(text) for text in data["pages"]]


def decode(action):
    check(action.get("kIEn") is True, "disabled")
    kind = action["KEY_TYPE"]
    if kind == "CALCULATE_STATES_ACTION":
        check(set(action) == {"KEY_TYPE", "kIEn", "kS1", "kS2", "kC", "kV"}, "calculation")
        check(same(parse(action["kS1"]), VALUE) and action["kS2"] == DISPLAY, "binding")
        check(same(action["kC"], 1) and action["kV"] == "1", "increment")
        return "increment"
    if kind == "GOTO_PAGE_ACTION":
        check(set(action) == {"KEY_TYPE", "kIEn", "KEY_PAGE_NAME"}, "navigation")
        check(action["KEY_PAGE_NAME"] in TARGETS, "external-target")
        return "go-" + TARGETS[action["KEY_PAGE_NAME"]]
    if kind == "SET_CUSTOM_STATE_ACTION":
        check(same(action, {"KEY_TYPE": kind, "kIEn": True, "kSI": COUNTER,
                            "kPN": NAME, "kSV": "0"}), "reset")
        return "reset"
    raise ValueError("unapproved-action")


def validate(pages):
    actions, ids = {}, set()
    for letter, page in zip("AB", pages, strict=True):
        check(page["KEY_ID"] == "fxlabab01" + letter.lower(), "page-id")
        check(page["KEY_TITLE"] == "FX Labor AB r001 " + letter, "title")
        check((page["VERSION"], page["KEY_ROWS"], page["KEY_COLUMNS"]) == (2, 2, 3), "layout")
        matrix = page["BUTTONS"]
        check(len(matrix) == 15 and all(len(row) == 15 for row in matrix), "matrix")
        check([t["T"] for t in matrix[0][:3]] == [letter, "ZÄHLER", DISPLAY], "display")
        for y, row in enumerate(matrix):
            for x, tile in enumerate(row):
                if tile == {}:
                    continue
                pos = (letter, y, x)
                check((y == 0 and x < 3) or pos in (PRESS, RESET, BACK), "unexpected-tile")
                check(tile["id"] not in ids, "duplicate-id")
                ids.add(tile["id"])
                check(tile["COLS"] == tile["ROWS"] == 1, "overlap")
                check(tile["E"] == tile["C"] == tile["kIAs"] == [], "extra-actions")
                check(tile["I"] == tile["Ialt"] == "", "assets")
                if tile["A"]:
                    actions[pos] = [decode(a) for a in tile["A"]]
    check(actions == {PRESS: ["increment", "go-B"], RESET: ["reset"], BACK: ["go-A"]}, "order")
    check(len(ids) == 9, "tile-count")
    return actions


def simulate(actions):
    # Nur die zuvor geprüften Symbole aus dem Paket. Keine Verbindung zu Touch Portal.
    def step(state, position, row=None):
        page, count = state
        check(position[0] == page, "wrong-page")
        commands = actions[position] if row is None else [actions[position][row]]
        for op in commands:
            if op == "increment":
                count += 1
            elif op == "reset":
                count = 0
            elif op in ("go-A", "go-B"):
                page = op[-1]
            else:
                raise ValueError("operation")
        return (page, count)

    start = ("A", 0)
    only_second = step(start, PRESS, 1)
    first = step(start, PRESS)
    returned = step(first, BACK)
    second = step(returned, PRESS)
    cleared = step(step(second, BACK), RESET)
    check(only_second == ("B", 0), "isolated-goto")
    check([first, returned, second, cleared] == [("B", 1), ("A", 1), ("B", 2), start], "cycle")
    check(step(returned, RESET) == start and step(start, RESET) == start, "reset-cycle")
    reference = parse((ROOT / "references/evidence/r004/editor-navigation.json").read_bytes())
    attempts = reference["attempts"]
    check([t["id"] for t in attempts] == ["N01", "N02", "N03", "N04"], "cases")
    check(all(t["counter"]["delta"] is None for t in attempts[:3]), "editor-assumption")
    check(attempts[3]["trace"] == actions[PRESS] and attempts[3]["counter"]["delta"] == first[1]
          and attempts[3]["device"]["target"] == first[0], "model")
    return {"source": "simulation", "line2Only": only_second,
            "pressReturnPressReturnReset": [start, first, returned, second, step(second, BACK), cleared],
            "fourWayModel": "r004/N01-N04", "editorCounterDelta": [None, None, None]}


def controls(blob):
    denied = []
    for reason in ("order", "external-target", "increment", "binding", "reset", "disabled",
                   "unapproved-action", "extra-actions", "display", "duplicate-id", "unexpected-tile"):
        pages = unpack(blob)
        a, b = [p["BUTTONS"] for p in pages]
        press = a[1][0]["A"]
        match reason:
            case "order": press.reverse()
            case "external-target": press[1]["KEY_PAGE_NAME"] = "\\(main).tml"
            case "increment": press[0]["kV"] = "2"
            case "binding": press[0]["kS2"] = "0"
            case "reset": a[1][2]["A"][0]["kSI"] = "_foreign"
            case "disabled": press[0]["kIEn"] = False
            case "unapproved-action": press[0]["KEY_TYPE"] = "PLUGIN_ACTION"
            case "extra-actions": b[0][0]["E"] = [press[0]]
            case "display": b[0][2]["T"] = "0"
            case "duplicate-id": b[0][0]["id"] = a[0][0]["id"]
            case "unexpected-tile": a[14][14] = a[1][0]
        changed = BytesIO()
        with ZipFile(changed, "w") as package:
            package.writestr("version.json", '{"version":2}')
            package.writestr("data.json", json.dumps({
                "pages": [json.dumps(p) for p in pages], "values": [VALUE], "flows": []
            }))
        try:
            validate(unpack(changed.getvalue()))
        except ValueError as exc:
            check(str(exc) == reason, "unexpected-rejection")
            denied.append(reason)
        else:
            raise ValueError("negative-control")
    return denied


def audit():
    blob = ARCHIVE.read_bytes()
    pages = unpack(blob)
    actions = validate(pages)
    check(blob == archive(), "archive-drift")
    return {
        "revision": "testseite-r001", "archive": ARCHIVE.name,
        "sha256": sha256(blob).hexdigest(), "bytes": len(blob),
        "pages": [p["KEY_TITLE"] for p in pages], "counter": VALUE,
        "press": actions[PRESS], "back": actions[BACK], "reset": actions[RESET],
        "simulation": simulate(actions), "rejected": controls(blob),
        "import": "untested", "desktop": "untested", "tablet": "untested",
        "pageChange": "untested", "mcp12": "open"
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = audit()
    if args.check:
        check(same(result, parse(REPORT.read_bytes())), "report-drift")
        print("AB r001 OK | 2 Seiten | 1 Wert | 11 Negativkontrollen | kein Live-Test")
    else:
        print(json.dumps(result, indent=2))
