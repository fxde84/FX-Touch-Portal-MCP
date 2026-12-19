"""Prüft die Testseite am Archiv, ohne Touch Portal zu öffnen."""
import argparse
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from itertools import product
import json
from zipfile import ZipFile

from bauen import color
from pruefen import COUNTER, DISPLAY, NAME, check, decode, parse, same
from standardtaste import feedback
from standardtaste_test import contrast
from wertprobe import PACKAGE, archive

REPORT = PACKAGE.parents[2] / "references/evidence/wert-r001/archiv.json"


def validate(page):
    check(page["KEY_TITLE"] == "FX Wertprobe r001" and page["KEY_ID"] == "fxlabwert01", "page")
    check([page["KEY_COLUMNS"], page["KEY_ROWS"]] == [3, 2] and not page["kENA"], "layout")
    grid = page["BUTTONS"]
    buttons = [(y, x) for y, row in enumerate(grid) for x, b in enumerate(row) if b]
    check(buttons == [(0, 1), (1, 0), (1, 1), (1, 2)], "positions")
    display = grid[0][1]
    check(display["T"] == "–" and display["TS"] >= 40 and not display["A"], "display")
    check(contrast(display["TC"], display["BG"]) >= 4.5, "contrast")
    check(same(display["E"], [{"KEY_TYPE": "AUTO_UPDATE_EVENT", "kIEn": True,
                               "kTxt": DISPLAY}]), "update")
    ids = set()
    for y, x in buttons:
        b = grid[y][x]
        check(b["id"] not in ids and b["id"].startswith("fxlab01w01"), "id")
        ids.add(b["id"])
        check(not b["C"] and not b["kIAs"] and not b["BiT"] and b["BiR"], "tile")
    actions = []
    for tile, title in zip(grid[1][:3], ("+1 bei 0", "+1", "Auf 0"), strict=True):
        check(tile["T"] == title and tile["TS"] == 22 and tile["TC"] == -1, "label")
        check(tile["BG"] == tile["BE"] == color("2766C7") and tile["E"] == [], "control")
        check(same(tile["A"][-3:], list(feedback(title))), "feedback")
        actions.append(tile["A"][:-3])
    gate, add, zero = actions
    check(list(map(len, actions)) == [3, 1, 1], "action-count")
    check(same(gate[0], {"kIEn": True, "KEY_TYPE": "EXTENDED_IF_STATEMENT", "kL": [{
        "vari": COUNTER, "varp": NAME, "varc": DISPLAY, "cmp": 0, "lc": 0, "val": "0"}]}), "gate")
    check(same(gate[2], {"kIEn": True, "KEY_TYPE": "LOGIC_IF_END_ACTION"}), "end")
    check(decode(gate[1]) == decode(add[0]) == "increment" and decode(zero[0]) == "reset", "operation")
    return actions


def simulate(actions):
    value = 0
    trace = []
    for key in [0, 0, 1, 2]:
        before = value
        sequence = actions[key]
        conditional = sequence[0]["KEY_TYPE"] == "EXTENDED_IF_STATEMENT"
        taken = not conditional or str(value) == sequence[0]["kL"][0]["val"]
        if taken:
            op = decode(sequence[1 if conditional else 0])
            value = value + 1 if op == "increment" else 0
        trace.append({"key": key, "before": before, "write": taken, "after": value})
    check([(t["after"], t["write"]) for t in trace] ==
          [(1, True), (1, False), (2, True), (0, True)], "sequence")
    return trace


def check_series(page):
    """Alle Folgen aus sechs abgeschlossenen Betätigungen der drei Tasten."""
    keys = page["BUTTONS"][1][:3]
    for key in keys:
        for bg in (key["BG"], key["A"][-3]["KEY_START_COLOR"]):
            check(contrast(key["TC"], bg) >= 4.5 and contrast(page["BG"], bg) >= 3, "contrast")

    def press(number, key):
        active, writes, visuals = True, 0, []
        for action in key["A"]:
            kind = action["KEY_TYPE"]
            if kind == "EXTENDED_IF_STATEMENT":
                active = str(number) == action["kL"][0]["val"]
            elif kind == "LOGIC_IF_END_ACTION":
                active = True
            elif active:
                if kind == "CALCULATE_STATES_ACTION":
                    number += int(action["kV"])
                    writes += 1
                elif kind == "SET_CUSTOM_STATE_ACTION":
                    number = int(action["kSV"])
                    writes += 1
                elif kind == "CHANGE_BUTTON_VISUALS_ACTION":
                    visuals.append((action["KEY_TITLE"], action["KEY_START_COLOR"]))
                elif kind == "TIMER_ACTION":
                    visuals.append(int(action["KEY_TIMER_VALUE"]))
                else:
                    raise ValueError("unapproved-action")
        check(visuals == [("Gedrückt", color("007F69")), 350, (key["T"], key["BG"])], "pulse")
        return number, writes

    # Sollwerte sind unabhängig von der ausgelesenen Aktionsfolge.
    for initial in (0, 1, 9):
        for sequence in product(range(3), repeat=6):
            number = initial
            for index in sequence:
                expected = (max(1, number), number + 1, 0)[index]
                write = int(index != 0 or number == 0)
                number, count = press(number, keys[index])
                check((number, count) == (expected, write), "series")


def audit():
    blob = PACKAGE.read_bytes()
    check(blob == archive(), "archive")
    with ZipFile(BytesIO(blob)) as p:
        check(p.namelist() == ["version.json", "data.json"], "members")
        check(same(parse(p.read("version.json")), {"version": 2}), "version")
        data = parse(p.read("data.json"))
    check(data["values"] == data["flows"] == [] and len(data["pages"]) == 1, "data")
    page = parse(data["pages"][0])
    trace = simulate(validate(page))
    check_series(page)
    rejected = []
    for case in ("display", "update", "gate", "end", "binding", "reset", "feedback", "action-count"):
        changed = deepcopy(page)
        display = changed["BUTTONS"][0][1]
        left, middle, right = changed["BUTTONS"][1][:3]
        match case:
            case "display": display["T"] = "0"
            case "update": display["E"][0]["kTxt"] = "0"
            case "gate": left["A"][0]["kL"][0]["cmp"] = 1
            case "end": left["A"][2]["kIEn"] = False
            case "binding": middle["A"][0]["kS2"] = "wrong"
            case "reset": right["A"][0]["kSI"] = "wrong"
            case "feedback": left["A"][-2]["KEY_TIMER_VALUE"] = "0"
            case "action-count": middle["A"].insert(0, middle["A"][0])
        try:
            validate(changed)
        except ValueError as exc:
            check(str(exc) == case, "reason")
            rejected.append(case)
        else:
            raise ValueError("control")
    return {"revision": "wert-r001", "archive": PACKAGE.name, "sha256": sha256(blob).hexdigest(),
            "bytes": len(blob), "newValues": 0, "counter": COUNTER, "rejected": rejected,
            "source": "archive-model", "trace": trace, "live": None, "phone": None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = audit()
    if args.check:
        check(same(parse(REPORT.read_bytes()), result), "report-drift")
        print("Wertprobe r001 OK | 8 Negativkontrollen | 2187 Tastenfolgen | nur offline")
    else:
        print(json.dumps(result, indent=2))
