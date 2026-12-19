"""Archivvertrag der isolierten Druckprobe und Kontrollen für neue Labortasten."""
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
from zipfile import ZipFile

from bauen import color, goto, increment
from pruefen import check, parse, same
from standardtaste import PACKAGE, archive, standardtaste

REPORT = PACKAGE.parents[2] / "references/evidence" / "testseite-r001" / "standardtaste.json"


def brightness(argb):
    def linear(channel):
        v = channel / 255
        return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
    rgb = [(argb >> shift) & 255 for shift in (16, 8, 0)]
    return sum(k * linear(v) for k, v in zip((.2126, .7152, .0722), rgb))


def contrast(a, b):
    x, y = sorted([brightness(a), brightness(b)])
    return (y + .05) / (x + .05)


def validate(page):
    grid = page["BUTTONS"]
    buttons = [(y, x) for y, row in enumerate(grid) for x, b in enumerate(row) if b]
    check(buttons == [(0, 1)] and [page["KEY_COLUMNS"], page["KEY_ROWS"]] == [3, 1], "grid")
    t = grid[0][1]
    check(t["BiT"] is False and t["BiR"] is True, "surface")
    check(t["TS"] == 22 and t["T"] == "Tippen" and t["TC"] == -1, "label")
    check(t["E"] == t["C"] == t["kIAs"] == [], "extra")
    check(len(t["A"]) == 3, "count")
    start, timer, end = t["A"]
    check(same(timer, {"kIEn": True, "KEY_TYPE": "TIMER_ACTION", "TT": 0,
                       "KEY_TIMER_VALUE": "350", "kTS": 1}), "timer")
    check(t["BG"] == t["BE"] == color("2766C7"), "rest")
    ratios = {}
    for action, title, bg in [(start, "Gedrückt", color("007F69")), (end, t["T"], t["BG"])]:
        check(action["KEY_TYPE"] == "CHANGE_BUTTON_VISUALS_ACTION"
              and action["kIEn"] is True and action["KEY_TITLE"] == title, "appearance")
        check(action["KEY_START_COLOR"] == action["KEY_END_COLOR"] == bg, "background")
        check({k for k, v in action.items() if v is True}
              == {"kIEn", "KEY_IS_CHANGE_TITLE", "KEY_IS_CHANGE_BG_COLOR"}, "flags")
        text, fill = contrast(t["TC"], bg), contrast(page["BG"], bg)
        check(text >= 4.5 and fill >= 3, "contrast")
        ratios[title] = {"text": round(text, 2), "tile": round(fill, 2)}
    return ratios


def audit():
    blob = PACKAGE.read_bytes()
    check(blob == archive(), "archive")
    with ZipFile(BytesIO(blob)) as p:
        check(p.namelist() == ["version.json", "data.json"], "members")
        check(parse(p.read("version.json")) == {"version": 2}, "version")
        data = parse(p.read("data.json"))
    check(data["values"] == data["flows"] == [] and len(data["pages"]) == 1, "data")
    page = parse(data["pages"][0])
    ratios = validate(page)
    rejected = []
    for case in ("surface", "label", "timer", "background", "count", "extra", "contrast"):
        changed = deepcopy(page)
        tile = changed["BUTTONS"][0][1]
        match case:
            case "surface": tile["BiT"] = True
            case "label": tile["TS"] = tile["TC"]
            case "timer": tile["A"][1]["KEY_TIMER_VALUE"] = "3500"
            case "background": tile["A"][2]["KEY_END_COLOR"] = 0
            case "count": tile["A"].append(goto("B"))
            case "extra": tile["E"].append(increment())
            case "contrast": changed["BG"] = tile["BG"]
        try:
            validate(changed)
        except ValueError as exc:
            check(str(exc) == case, "reason")
            rejected.append(case)
        else:
            raise ValueError("control")
    example = standardtaste("probe", "+1 → B", increment(), goto("B"))
    check(example["A"] == [increment(), goto("B")], "row-order")
    return {"revision": "standardtaste-r001", "archive": PACKAGE.name,
            "sha256": sha256(blob).hexdigest(), "bytes": len(blob),
            "contrast": ratios, "designMs": 350, "rejected": rejected,
            "navigationRowsPreserved": True, "live": None, "phone": None}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = audit()
    if args.check:
        check(same(parse(REPORT.read_bytes()), result), "report-drift")
        print("Standardtaste OK | 7 Negativkontrollen | nur offline")
    else:
        print(json.dumps(result, indent=2))
