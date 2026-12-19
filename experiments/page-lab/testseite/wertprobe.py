"""Eine lokale Testseite für den vorhandenen A/B-Laborzähler. Kein Profilzugriff."""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from bauen import REF, VALUE, color, compact, increment, reset
from standardtaste import feedback, page as blank_with_sample, standardtaste

from bauen import OUTPUT
PACKAGE = OUTPUT / "FX-Wertprobe-r001.tpz2"


def page():
    result = blank_with_sample()
    grid = [[{} for _ in range(15)] for _ in range(15)]
    result.update(KEY_TITLE="FX Wertprobe r001", KEY_ID="fxlabwert01", KEY_ROWS=2, BUTTONS=grid)
    # Der Strich kennzeichnet die fehlende Initialisierung. Keine vorgetäuschte Null.
    display = standardtaste("w01number", "–", background="182D44")
    display.update(TS=44, TC=color("65F3D0"),
                   E=[{"KEY_TYPE": "AUTO_UPDATE_EVENT", "kIEn": True, "kTxt": REF}])
    grid[0][1] = display
    condition = {"KEY_TYPE": "EXTENDED_IF_STATEMENT", "kIEn": True, "kL": [{
        "vari": VALUE["STATE_ID"], "varp": VALUE["STATE_PRETTY_NAME"],
        "varc": REF, "cmp": 0, "lc": 0, "val": "0"}]}
    end = {"KEY_TYPE": "LOGIC_IF_END_ACTION", "kIEn": True}
    # Feedback nach dem Ende der Bedingung, auch bei einer gesperrten Addition.
    grid[1][0] = standardtaste("w01gate", "+1 bei 0", condition, increment(), end, *feedback("+1 bei 0"))
    grid[1][1] = standardtaste("w01add", "+1", increment(), *feedback("+1"))
    grid[1][2] = standardtaste("w01zero", "Auf 0", reset(), *feedback("Auf 0"))
    return result


def archive():
    # Den bestehenden Zähler nur referenzieren. Keine Definition importieren.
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
