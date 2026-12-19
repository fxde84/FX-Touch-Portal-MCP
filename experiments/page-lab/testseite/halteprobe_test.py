"""Archiv und Modell der Halteprobe getrennt von der iPhone-Beobachtung."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json

from bauen import color, goto
from halteprobe import PACKAGE, archive, page
from inventar import read_pages, registered
from pruefen import ROOT, check, parse, same
from standardtaste import appearance, feedback
from standardtaste_test import contrast

REPORT = ROOT / "references/evidence/halten-r001/archiv.json"


def validate(p):
    grid = p["BUTTONS"]
    check([(y, x) for y, row in enumerate(grid) for x, b in enumerate(row) if b]
          == [(0, 0), (0, 2)], "positions")
    left, _, right = grid[0][:3]
    for b, label in ((left, "Tippen"), (right, "Halten")):
        check(b["T"] == label and b["TS"] == 22 and b["BiR"] and not b["BiT"], "label")
        check(b["TC"] == -1 and b["BG"] == b["BE"] == color("2766C7"), "rest")
        check(b["E"] == b["C"] == b["kIAs"] == [], "extra")
        for bg in (b["BG"], color("007F69")):
            check(contrast(b["TC"], bg) >= 4.5 and contrast(p["BG"], bg) >= 3, "contrast")
    check(left["id"] != right["id"], "id")
    check("HCV" not in left and same(left["A"], list(feedback("Tippen"))), "pulse")
    check(right["A"] == [], "press")
    check(same(right.get("HCV"), appearance("Gehalten", "007F69")), "hold")
    check(same(p, page()), "unexpected")
    return left, right


def audit():
    blob = registered(PACKAGE)
    pages, values = read_pages(blob)
    check(len(pages) == 1 and values == [] and blob == archive(), "archive")
    left, right = validate(pages[0])
    rejected = []
    for case in ("positions", "id", "label", "rest", "extra", "pulse", "press", "hold", "unexpected"):
        p = deepcopy(pages[0])
        a, _, b = p["BUTTONS"][0][:3]
        match case:
            case "positions": p["BUTTONS"][12][14] = b
            case "id": b["id"] = a["id"]
            case "label": b["T"] = "Tippen"
            case "rest": b["BG"] = 0
            case "extra": b["E"].append(goto("B"))
            case "pulse": a["A"][1]["KEY_TIMER_VALUE"] = "1000"
            case "press": b["A"].extend(a["A"])
            case "hold": b["HCV"]["KEY_IS_CHANGE_TITLE"] = False
            case "unexpected": b["H"] = [{"KEY_TYPE": "PLUGIN_ACTION"}]
        try:
            validate(p)
        except ValueError as exc:
            check(str(exc) == case, "reason")
            rejected.append(case)
        else:
            raise ValueError("control")
    return {"source": "archive", "revision": "halten-r001", "archive": PACKAGE.name,
            "sha256": sha256(blob).hexdigest(), "bytes": len(blob), "pages": 1,
            "pulse": {"title": left["T"], "timerMs": int(left["A"][1]["KEY_TIMER_VALUE"])},
            "hold": {"title": right["T"], "temporary": right["HCV"]["KEY_TITLE"],
                     "timerMs": None, "actions": len(right["A"])},
            "rejected": rejected, "live": None, "phone": None, "plugin": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = audit()
    if args.check:
        check(same(result, parse(REPORT.read_bytes())), "report-drift")
        print("Halteprobe r001 OK | 9 Negativkontrollen | nur offline")
    else:
        print(json.dumps(result, indent=2))
