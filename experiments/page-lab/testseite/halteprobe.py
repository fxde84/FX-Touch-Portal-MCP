"""Zwei optische Standardtasten. Kein Plugin, kein Wert und keine Tastatureingabe."""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from bauen import compact
from standardtaste import DOWN, appearance, feedback, page as template, standardtaste

from bauen import OUTPUT
PACKAGE = OUTPUT / "FX-Halteprobe-r001.tpz2"


def page():
    result = template()
    grid = [[{} for _ in range(15)] for _ in range(15)]
    result.update(KEY_TITLE="FX Halteprobe r001", KEY_ID="fxlabhold01", BUTTONS=grid)
    grid[0][0] = standardtaste("h01pulse", "Tippen", *feedback("Tippen"))
    held = standardtaste("h01hold", "Halten")
    # Temporäre Halteansicht. Die Rückkehr wird nicht per Timer simuliert.
    held["HCV"] = appearance("Gehalten", DOWN)
    grid[0][2] = held
    return result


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
    print(PACKAGE.name, len(payload), "Bytes")
