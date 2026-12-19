"""GV-L01. TPZ2, ST01-Vertrag und lokales Feedback getrennt vom Gerätebefund."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json

from bauen import goto
from inventar import read_pages, registered, scan
from pruefen import ROOT, check, parse, same
from sichtprobe import PACKAGE, archive, page
from standardtaste_test import audit as check_st01
from standardtaste_test import PACKAGE as ST01

REPORT = ROOT / "references/evidence/sicht-r001/archiv.json"
EXPECTED = ["Links", "Größe", "Zwei Wörter", "Rechts",
            "A1", "Zwei\nZeilen", "Lange Beschriftung", "Ende"]


def validate(p, reference):
    inventory = scan([([p], [])])
    check(inventory["buttonsAndLabels"] == 8 and
          same([p["KEY_COLUMNS"], p["KEY_ROWS"], p["BTN_MARGIN"]], [4, 2, 5]), "grid")
    for i, label in enumerate(EXPECTED):
        y, x = divmod(i, 4)
        button = p["BUTTONS"][y][x]
        # Gegen die bereits geprüfte ST01 aus dem Referenzarchiv vergleichen.
        expected = deepcopy(reference)
        expected.update(id=f"fxlab01sicht{y}{x}", T=label)
        expected["A"][2]["KEY_TITLE"] = label
        check(same(button, expected), "standard")
    check(same(p, page()), "page")
    return inventory["packages"][0]


def simulate(button):
    elapsed = 0
    states = [(elapsed, button["T"], button["BG"])]
    for action in button["A"]:
        if action["KEY_TYPE"] == "TIMER_ACTION":
            elapsed += int(action["KEY_TIMER_VALUE"])
        else:
            check(action["KEY_TYPE"] == "CHANGE_BUTTON_VISUALS_ACTION", "action")
            states.append((elapsed, action["KEY_TITLE"], action["KEY_START_COLOR"]))
    check(len(states) == 3 and states[1][:2] == (0, "Gedrückt") and
          states[1][2] != states[0][2] and states[2] == (350, *states[0][1:]), "feedback")


def audit():
    check_st01()
    reference = read_pages(registered(ST01))[0][0]["BUTTONS"][0][1]
    blob = registered(PACKAGE)
    pages, values = read_pages(blob)
    check(len(pages) == 1 and values == [] and blob == archive(), "archive")
    p = pages[0]
    inventory = validate(p, reference)
    for row in p["BUTTONS"][:2]:
        for button in row[:4]:
            simulate(button)
    rejected = []
    for case, reason in (("hidden", "hidden"), ("duplicate", "button-id"),
                         ("line-break", "standard"), ("external", "action"),
                         ("navigation", "destination"), ("hold", "standard"),
                         ("duration", "standard"), ("spacing", "grid")):
        changed = deepcopy(p)
        grid = changed["BUTTONS"]
        b = grid[1][1]
        match case:
            case "hidden": grid[14][14] = b
            case "duplicate": b["id"] = grid[0][0]["id"]
            case "line-break": b["T"] = "Zwei Zeilen"
            case "external": b["A"].append({"KEY_TYPE": "PLUGIN_ACTION", "kIEn": True})
            case "navigation": b["A"].append(goto("B"))
            case "hold": b["HA"] = [goto("A")]
            case "duration": b["A"][1]["KEY_TIMER_VALUE"] = "500"
            case "spacing": changed["BTN_MARGIN"] = 0
        try:
            validate(changed, reference)
        except ValueError as exc:
            check(str(exc) == reason, "reason")
            rejected.append(case)
        else:
            raise ValueError(case)
    return {"revision": "sicht-r001", "archive": PACKAGE.name,
            "sha256": sha256(blob).hexdigest(), "bytes": len(blob),
            "inventory": inventory, "labels": [EXPECTED[:4], EXPECTED[4:]],
            "rejected": rejected, "simulation": {"restored": 8, "virtualMs": 350},
            "editor": None, "iphone": None, "tablet": None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    result = audit()
    if parser.parse_args().check:
        check(same(result, parse(REPORT.read_bytes())), "report-drift")
        print("Sichtprobe r001 OK | 8 Tasten | 8 Negativkontrollen | nur offline")
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))
