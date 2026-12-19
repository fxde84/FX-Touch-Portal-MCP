"""GV-L02. Nur Sollzustände und bereinigte Sichtbefunde, kein Zugriff auf Geräte."""
from itertools import product

from pruefen import ROOT, check, parse


DEVICES = ("iphone", "tablet")
PAGES = ("main", "lab")
REPORT = ROOT / "references/evidence/navigation-r001/live.json"


def complete(pair):
    return (isinstance(pair, dict) and pair.keys() == set(DEVICES)
            and all(value in PAGES for value in pair.values()))


def classify(before, device, page, after):
    check(device in DEVICES and page in PAGES, "route")
    if not complete(before) or not complete(after) or before[device] == page:
        return "unclear"
    expected = {**before, device: page}
    if after == expected:
        return "isolated"
    if after == before:
        return "unchanged"
    return "other-device-changed"


def simulate():
    cases = 0
    for phone, tablet, device in product(PAGES, PAGES, DEVICES):
        before = {"iphone": phone, "tablet": tablet}
        other = "iphone" if device == "tablet" else "tablet"
        changed = {key: ("main" if value == "lab" else "lab")
                   for key, value in before.items()}
        goal = changed[device]
        for after, result in (({**before, device: goal}, "isolated"),
                              (before, "unchanged"),
                              (changed, "other-device-changed"),
                              ({**before, other: changed[other]}, "other-device-changed"),
                              ({device: goal}, "unclear"),
                              ({device: goal, other: "unknown"}, "unclear")):
            check(classify(before, device, goal, after) == result, "observation")
        check(classify(before, device, before[device], before) == "unclear", "same")
        cases += 1
    return cases


if __name__ == "__main__":
    print(f"Offline | {simulate()} Ausgangsfälle mit je 7 Kontrollen")
    if REPORT.is_file():
        steps = parse(REPORT.read_bytes())["attempts"]
        check(isinstance(steps, list) and steps, "attempts")
        for step in steps:
            result = classify(step["before"], step["device"], step["page"], step["after"])
            check(result == step["result"], "verdict")
        print(f"Protokoll | {len(steps)} Bewertungen geprüft | kein Live-Aufruf")
