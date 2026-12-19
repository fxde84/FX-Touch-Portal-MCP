"""Eine neutrale Seite für den Gerätevergleich. Kein Zugriff auf Touch Portal."""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from bauen import compact
from standardtaste import feedback, page as template, standardtaste

from bauen import OUTPUT
PACKAGE = OUTPUT / "FX-Sichtprobe-r001.tpz2"
LABELS = (
    ("Links", "Größe", "Zwei Wörter", "Rechts"),
    ("A1", "Zwei\nZeilen", "Lange Beschriftung", "Ende"),
)


def page():
    result = template()
    grid = [[{} for _ in range(15)] for _ in range(15)]
    result.update(KEY_TITLE="FX Sichtprobe r001", KEY_ID="fxlabsicht01",
                  KEY_ROWS=2, KEY_COLUMNS=4, BUTTONS=grid)
    for y, row in enumerate(LABELS):
        for x, label in enumerate(row):
            grid[y][x] = standardtaste(f"sicht{y}{x}", label, *feedback(label))
    return result


def archive():
    data = {"pages": [compact(page())], "values": [], "flows": []}
    buf = BytesIO()
    with ZipFile(buf, "w") as package:
        for name, body in (("version.json", {"version": 2}), ("data.json", data)):
            entry = ZipInfo(name, date_time=(2026, 12, 16, 0, 0, 0))
            entry.create_system = 0
            package.writestr(entry, compact(body).encode("utf-8"))
    return buf.getvalue()


if __name__ == "__main__":
    payload = archive()
    if not PACKAGE.exists():
        with PACKAGE.open("xb") as target:
            target.write(payload)
    elif PACKAGE.read_bytes() != payload:
        raise SystemExit("Abweichende Datei bleibt erhalten.")
    print(PACKAGE.name, len(payload), "Bytes")
