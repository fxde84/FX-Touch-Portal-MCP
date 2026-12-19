"""Nur Seitenlabor r001. Zwei Seiten und ein numerischer Wert, ohne Import."""
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
OUTPUT = HERE.parents[2] / ".build/page-lab"
OUTPUT.mkdir(parents=True, exist_ok=True)
ARCHIVE = OUTPUT / "FX-Labor-AB-r001.tpz2"
VALUE = {
    "STATE_ID": "_fxlab_ab_r001_count", "STATE_PRETTY_NAME": "FX Labor AB r001 Zaehler",
    "STATE_DEFAULT_VALUE": "0", "STATE_COLOR": "#32d7bd", "kiP": 0, "kT": 1,
}
REF = "${value:" + VALUE["STATE_ID"] + "}"
TITLES = {letter: f"FX Labor AB r001 {letter}" for letter in "AB"}


def compact(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def goto(letter):
    return {"KEY_TYPE": "GOTO_PAGE_ACTION", "kIEn": True,
            "KEY_PAGE_NAME": "\\" + TITLES[letter] + ".tml"}


def increment():
    # Value Calculations. Das Ziel ist selbst ein JSON-Text.
    return {"KEY_TYPE": "CALCULATE_STATES_ACTION", "kIEn": True,
            "kS1": compact(VALUE), "kS2": REF, "kC": 1, "kV": "1"}


def reset():
    return {"KEY_TYPE": "SET_CUSTOM_STATE_ACTION", "kIEn": True,
            "kSI": VALUE["STATE_ID"], "kPN": VALUE["STATE_PRETTY_NAME"], "kSV": "0"}


def color(rgb):
    return int(rgb, 16) - (1 << 24)  # deckendes ARGB als vorzeichenbehaftetes Int32


def tile(name, label, background, *actions, ink="F5F9FC"):
    bg = color(background)
    return {
        "id": "fxlab01" + name, "T": label, "A": list(actions), "E": [], "C": [],
        "COLS": 1, "ROWS": 1, "BG": bg, "BE": bg, "BD": 1, "FF": "Default",
        "TA": 5, "TP": 2, "TC": color(ink), "TS": color(ink), "TO": 4, "THO": 4,
        "I": "", "Ialt": "", "ITS": True, "IiS": False, "BiR": True, "BiT": True,
        "inB": False, "inC": 0, "inS": "", "GUid": -1, "GUdata": "",
        "kMT": 0, "kMB": 0, "kML": 0, "kMR": 0, "kIAs": [], "kCT": 1,
        "kSIP": 0, "kSVP": 0, "kSTP": 0, "kSD": 0, "kSCTM": 0, "TELS": 5,
    }


def page(letter):
    # Die Exportmatrix hat 15 x 15 Positionen. Nur 3 x 2 sind sichtbar.
    grid = [[{} for _ in range(15)] for _ in range(15)]
    accent = "45E0C2" if letter == "A" else "FFC46B"
    grid[0][0] = tile(letter + "mark", letter, accent, ink="0B1826")
    grid[0][1] = tile(letter + "text", "ZÄHLER", "182D44", ink="C5D8E9")
    grid[0][2] = tile(letter + "read", REF, "182D44", ink=accent)
    # Druck, Rückkehr und Nullstellung liegen auf drei verschiedenen Feldern.
    if letter == "A":
        grid[1][0] = tile("press", "+1  →  B", "14695F", increment(), goto("B"))
        grid[1][2] = tile("reset", "Auf 0", "543246", reset())
    else:
        grid[1][1] = tile("back", "Zurück A", "34527D", goto("A"))
    return {
        "VERSION": 2, "KEY_ID": "fxlabab01" + letter.lower(), "KEY_TITLE": TITLES[letter],
        "KEY_ROWS": 2, "KEY_COLUMNS": 3, "BUTTONS": grid, "BTN_MARGIN": 2,
        "MAX": False, "BG": color("0B1826"), "BGI": "", "PO": 1, "GUid": -1,
        "GUdata": "", "kGB": False, "kPL": 0, "kBN": False, "kENA": 0,
        "kATY": 0, "kATO": "", "kFM": 0,
    }


def archive():
    data = {"pages": [compact(page(letter)) for letter in "AB"], "values": [VALUE], "flows": []}
    buf = BytesIO()
    with ZipFile(buf, "w") as package:
        for name, body in (("version.json", {"version": 2}), ("data.json", data)):
            entry = ZipInfo(name, date_time=(2026, 12, 15, 0, 0, 0))
            entry.create_system = 0
            package.writestr(entry, compact(body).encode("utf-8"))
    return buf.getvalue()


if __name__ == "__main__":
    payload = archive()
    if ARCHIVE.exists():
        if ARCHIVE.read_bytes() != payload:
            raise SystemExit("Das vorhandene Paket weicht ab. Kein Überschreiben.")
    else:
        with ARCHIVE.open("xb") as target:
            target.write(payload)
    print(f"{ARCHIVE.name} · {len(payload)} Bytes")
