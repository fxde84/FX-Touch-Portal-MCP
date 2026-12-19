"""Sichtbare Labortasten und eine isolierte Druckprobe. Kein Profilzugriff."""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from bauen import color, compact, tile

HERE = Path(__file__).resolve().parent
from bauen import OUTPUT
PACKAGE = OUTPUT / "FX-Standardtaste-r001.tpz2"
PAPER = "0B1826"
INK = "FFFFFF"
# Helle Schrift bleibt in beiden Zuständen erhalten.
READY = "2766C7"
DOWN = "007F69"
DURATION_MS = 350


def standardtaste(name, title, *actions, background=READY):
    """Sichtbare Grundform. Die übergebene Aktionsfolge bleibt unverändert."""
    button = tile(name, title, background, *actions, ink=INK)
    button.update(BiT=False, BiR=True, TS=22, TO=0, THO=0)
    return button


def appearance(title, background):
    """Nur Titel und Hintergrund der eigenen Taste ändern."""
    return {
        "KEY_TYPE": "CHANGE_BUTTON_VISUALS_ACTION", "kIEn": True,
        "KEY_IS_CHANGE_TITLE": True, "KEY_TITLE": title,
        "KEY_IS_CHANGE_BG_COLOR": True, "KEY_START_COLOR": color(background),
        "KEY_END_COLOR": color(background), "kiBD": False, "kC": False,
        "KEY_IS_CHANGE_ICON": False, "KEY_IS_CHANGE_TEXT_COLOR": False,
        "KEY_IS_CHANGE_ALIGN_HOR": False, "KEY_IS_CHANGE_ALIGN_VERT": False,
        "KEY_IS_CHANGE_IS_TRANSPARENT": False, "KEY_IS_CHANGE_IS_ROUNDED": False,
        "KEY_IS_CHANGE_IS_FULL_ICON": False,
    }


def feedback(title, background=READY):
    """Separater optischer Impuls. Er hält die aktuelle Aktionsfolge kurz an."""
    return (
        appearance("Gedrückt", DOWN),
        {"KEY_TYPE": "TIMER_ACTION", "kIEn": True, "TT": 0,
         "KEY_TIMER_VALUE": str(DURATION_MS), "kTS": 1},
        appearance(title, background),
    )


def page():
    grid = [[{} for _ in range(15)] for _ in range(15)]
    grid[0][1] = standardtaste("pulse", "Tippen", *feedback("Tippen"))
    return {
        "VERSION": 2, "KEY_ID": "fxlabpulse01", "KEY_TITLE": "FX Standardtaste r001",
        "KEY_ROWS": 1, "KEY_COLUMNS": 3, "BUTTONS": grid, "BTN_MARGIN": 5,
        "MAX": False, "BG": color(PAPER), "BGI": "", "PO": 1, "GUid": -1,
        "GUdata": "", "kGB": False, "kPL": 0, "kBN": False, "kENA": 0,
        "kATY": 0, "kATO": "", "kFM": 0,
    }


def archive():
    data = {"pages": [compact(page())], "values": [], "flows": []}
    buf = BytesIO()
    with ZipFile(buf, "w") as package:
        for name, body in (("version.json", {"version": 2}), ("data.json", data)):
            entry = ZipInfo(name, date_time=(2026, 12, 15, 0, 0, 0))
            entry.create_system = 0
            package.writestr(entry, compact(body).encode("utf-8"))
    return buf.getvalue()


if __name__ == "__main__":
    payload = archive()
    if PACKAGE.exists():
        if PACKAGE.read_bytes() != payload:
            raise SystemExit("Abweichende Datei bleibt erhalten.")
    else:
        with PACKAGE.open("xb") as target:
            target.write(payload)
    print(f"{PACKAGE.name} · {len(payload)} Bytes · nur lokales Archiv")
