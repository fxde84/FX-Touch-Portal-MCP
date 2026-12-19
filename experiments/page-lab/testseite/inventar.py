"""MCP10. Nur die drei registrierten Laborarchive und die zwei Brückenstände."""
import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
from zipfile import BadZipFile, ZipFile, ZIP_STORED

import pruefen as ab
import standardtaste_test as pulse
import wertprobe_test as value
from pruefen import ROOT, COUNTER, DISPLAY, check, parse, same

REPORT = ROOT / "references/evidence/plugin-r001/inventar.json"
COMPONENT = "de.fxde84.fxtest"
PACKAGES = ((ab.ARCHIVE, ab), (pulse.PACKAGE, pulse), (value.PACKAGE, value))
ALLOWED = {"GOTO_PAGE_ACTION", "CALCULATE_STATES_ACTION", "SET_CUSTOM_STATE_ACTION",
           "EXTENDED_IF_STATEMENT", "LOGIC_IF_END_ACTION", "CHANGE_BUTTON_VISUALS_ACTION",
           "TIMER_ACTION"}
LIMIT = 32768


def registered(path, limit=LIMIT):
    check(path.resolve() == path and path.is_file() and path.stat().st_size <= limit, "file")
    return path.read_bytes()


def declarations(manifest, profiles):
    check(manifest["id"] == COMPONENT and same([manifest["version"], manifest["api"]], [2, 10]),
          "component")
    category, = manifest["categories"]
    events, actions = category["events"], category["actions"]
    check(len(events) == len(actions) == len(profiles) == 5, "declaration-count")
    check(category["states"] == category["connectors"] == [], "capabilities")
    rows = []
    for (name, spec), event, action in zip(profiles.items(), events, actions, strict=True):
        prefix = COMPONENT + "." + name
        check(event["id"] == prefix + ".start" and action["id"] == prefix + ".reply", "pair")
        check([s["id"] for s in event["localstates"]] == [prefix + ".ticket"], "ticket")
        check(event["type"] == action["type"] == "communicate" and
              set(action["lines"]) == {"action"}, "action-kind")
        expected = [prefix + ".data." + field for field in ("ticket", *spec["fields"])]
        check([d["id"] for d in action["data"]] == expected, "fields")
        change = name in ("discord.target", "discord.return")
        check(spec.get("change", False) is change, "access")
        rows.append({"profile": name, "event": event["id"], "reply": action["id"],
                     "dataFields": len(expected), "hold": False, "change": change})
    return {"component": COMPONENT, "api": 10, "manifestVersion": 2, "profiles": rows,
            "states": 0, "connectors": 0, "declared": True, "installed": None,
            "configured": None, "live": None}


def plugin():
    reference = parse(registered(ROOT / "references/r002-entry.json", 131072))
    profiles = parse(registered(ROOT / "apps/touch-portal-plugin/fxtest/profiles.json"))
    archive = parse((ROOT / "references/evidence/r004/offline.json").read_bytes())["archive"]
    blob = registered(ROOT / ".build/fx-testbruecke-r003-offline.tpp", 262144)
    check(sha256(blob).hexdigest() == archive["sha256"], "tpp-hash")
    with ZipFile(BytesIO(blob)) as z:
        check(z.namelist() == archive["members"], "tpp-members")
        check(same(profiles, parse(z.read("fxtest/profiles.json"))), "profiles")
        current = parse(z.read("fxtest/entry.tp"))
    result = declarations(reference, profiles)
    check(declarations(current, profiles) == result, "revision")
    return {**result, "sources": ["r002-reference", "r003-offline"]}, reference, profiles


def read_pages(blob):
    # Keine Extraktion, kein Dateiname aus einem Archiv als Dateisystempfad.
    check(len(blob) <= LIMIT, "size")
    try:
        with ZipFile(BytesIO(blob)) as z:
            check(z.namelist() == ["version.json", "data.json"], "members")
            check(all(m.compress_type == ZIP_STORED and not m.flag_bits & 1 and
                      m.file_size == m.compress_size for m in z.infolist()), "format")
            check(same(parse(z.read("version.json")), {"version": 2}), "version")
            obj = parse(z.read("data.json"))
    except BadZipFile:
        raise ValueError("zip") from None
    check(set(obj) == {"pages", "values", "flows"} and obj["flows"] == [], "flows")
    check(type(obj["pages"]) is list and 1 <= len(obj["pages"]) <= 2, "pages")
    return [parse(text) for text in obj["pages"]], obj["values"]


def scan(packages):
    page_ids, tiles, titles, defined = set(), set(), set(), set()
    rows = []

    def claim(keys, name, reason):
        check(isinstance(name, str) and name and name.casefold() not in keys, reason)
        keys.add(name.casefold())

    for pages, values in packages:
        own = {v["STATE_ID"] for v in values}
        check(len(own) == len(values) and not own.intersection(defined), "duplicate-value")
        check(not values or same(values, [ab.VALUE]), "definition")
        defined.update(own)
        targets = {"\\" + p["KEY_TITLE"] + ".tml" for p in pages}
        refs, kinds, jumps = set(), Counter(), 0
        for page in pages:
            claim(page_ids, page["KEY_ID"], "page-id")
            claim(titles, page["KEY_TITLE"], "page-title")
            grid = page["BUTTONS"]
            check(len(grid) == 15 and all(len(row) == 15 for row in grid), "matrix")
            for y, row in enumerate(grid):
                for x, tile in enumerate(row):
                    if tile == {}:
                        continue
                    check(y < page["KEY_ROWS"] and x < page["KEY_COLUMNS"], "hidden")
                    claim(tiles, tile["id"], "button-id")
                    check(same([tile["ROWS"], tile["COLS"]], [1, 1]), "extent")
                    check(tile["C"] == tile["kIAs"] == [], "extra")
                    if tile["T"] == DISPLAY:
                        refs.add(COUNTER)
                    for category in ("A", "E"):
                        for action in tile[category]:
                            kind = action["KEY_TYPE"]
                            allowed = ALLOWED if category == "A" else {"AUTO_UPDATE_EVENT"}
                            check(kind in allowed and action["kIEn"] is True, "action")
                            kinds[kind] += 1
                            if kind == "GOTO_PAGE_ACTION":
                                check(action["KEY_PAGE_NAME"] in targets, "destination")
                                jumps += 1
                            elif kind == "CALCULATE_STATES_ACTION":
                                refs.add(parse(action["kS1"])["STATE_ID"])
                                check(action["kS2"] == DISPLAY, "binding")
                            elif kind == "SET_CUSTOM_STATE_ACTION":
                                refs.add(action["kSI"])
                            elif kind == "EXTENDED_IF_STATEMENT":
                                for term in action["kL"]:
                                    refs.add(term["vari"])
                                    check(term["varc"] == DISPLAY, "binding")
                            elif kind == "AUTO_UPDATE_EVENT":
                                check(action["kTxt"] == DISPLAY, "binding")
                                refs.add(COUNTER)
        rows.append({"pages": len(pages), "navigationLinks": jumps, "types": dict(sorted(kinds.items())),
                     "declaredValues": len(own), "externalValueIds": sorted(refs - own)})
    missing = {key for row in rows for key in row["externalValueIds"]} - defined
    check(not missing, "missing-value")
    return {"pages": len(page_ids), "buttonsAndLabels": len(tiles), "values": len(defined),
            "packages": rows}


def controls(reference, profiles, packages):
    rejected = []

    def reject(expected, fn, *args):
        try:
            fn(*args)
        except ValueError as exc:
            check(str(exc) == expected, "wrong-reason")
            rejected.append(expected)
        else:
            raise ValueError("unrecognized")

    for reason in ("component", "declaration-count", "capabilities", "pair", "ticket",
                   "action-kind", "fields", "access"):
        manifest, specs = deepcopy((reference, profiles))
        category = manifest["categories"][0]
        events, actions = category["events"], category["actions"]
        match reason:
            case "component": manifest["api"] = 9
            case "declaration-count": events.pop()
            case "capabilities": category["states"].append({})
            case "pair": actions[1]["id"] = actions[0]["id"]
            case "ticket": events[0]["localstates"].clear()
            case "action-kind": actions[0]["lines"]["onhold"] = []
            case "fields": actions[-1]["data"].pop()
            case "access": specs["discord.target"].pop("change")
        reject(reason, declarations, manifest, specs)

    reject("size", read_pages, bytes(LIMIT + 1))
    reject("zip", read_pages, b"")
    reject("zip", read_pages, ab.archive()[:-24])
    for reason, name, version in (("members", "../data.json", "{}"),
                                  ("members", "Data.json", "{}"),
                                  ("version", "data.json", '{"version":true}'),
                                  ("duplicate-key", "data.json", '{"version":2,"version":2}')):
        buf = BytesIO()
        with ZipFile(buf, "w") as z:
            z.writestr("version.json", version)
            z.writestr(name, "{}")
        reject(reason, read_pages, buf.getvalue())

    reject("missing-value", scan, [packages[2]])
    for reason in ("page-id", "page-title", "button-id", "matrix", "extent", "hidden",
                   "extra", "action", "destination", "binding", "duplicate-value"):
        changed = deepcopy(packages)
        a, b = changed[0][0]
        number = changed[2][0][0]
        cell = number["BUTTONS"][0][1]
        match reason:
            case "page-id": number["KEY_ID"] = b["KEY_ID"].upper()
            case "page-title": number["KEY_TITLE"] = a["KEY_TITLE"]
            case "button-id": cell["id"] = a["BUTTONS"][0][0]["id"]
            case "matrix": number["BUTTONS"].pop()
            case "extent": cell["ROWS"] = True
            case "hidden": number["BUTTONS"][14][14] = cell
            case "extra": cell["C"].append({})
            case "action": cell["E"][0]["KEY_TYPE"] = "PLUGIN_ACTION"
            case "destination": a["BUTTONS"][1][0]["A"][1]["KEY_PAGE_NAME"] = "\\unbekannt.tml"
            case "binding": cell["E"][0]["kTxt"] = "0"
            case "duplicate-value": changed[1][1].append(ab.VALUE)
        reject(reason, scan, changed)
    return rejected


def audit():
    inventory, reference, profiles = plugin()
    packages = []
    for path, contract in PACKAGES:
        blob = registered(path)
        report = parse(contract.REPORT.read_bytes())
        check(sha256(blob).hexdigest() == report["sha256"], "archive-hash")
        check(same(contract.audit(), report), "contract")
        packages.append(read_pages(blob))
    pages = scan(packages)
    for row, (path, _) in zip(pages["packages"], PACKAGES, strict=True):
        row["archive"] = path.name
    return {"source": "archive", "live": False, "phone": None, "plugin": inventory,
            "laboratory": pages, "rejected": controls(reference, profiles, packages)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        result = audit()
        if args.check:
            check(same(parse(REPORT.read_bytes()), result), "report-drift")
            print("Inventar OK | 2 Brückenstände | 3 TPZ2 | %d Negativkontrollen" % len(result["rejected"]))
        else:
            print(json.dumps(result, indent=2))
    except (ValueError, KeyError, TypeError, OSError, BadZipFile, RecursionError):
        raise SystemExit("Inventar abweichend oder unvollständig. Einzelprüfungen wiederholen.") from None
