"""Erzeugt ausschließlich synthetische S01-Dateien für die Archivprüfung."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "testseite"))
from bauen import compact
from standardtaste import page, standardtaste

OUTPUT = HERE.parents[2] / ".build" / "page-lab" / "abhaengigkeiten"
MODE = "_fx_s01_modus"


def action(kind, **fields):
    return dict(KEY_TYPE=kind, kIEn=True, **fields)


def value(key, initial):
    return dict(STATE_ID="_fx_s01_" + key, STATE_PRETTY_NAME="FX S01 " + key,
                STATE_DEFAULT_VALUE=initial, STATE_COLOR="#85edce", kiP=0, kT=0)


def layout(side, columns):
    obj = page()
    obj.update(KEY_ID="fxs01" + side, KEY_TITLE="FX S01 " + side,
               KEY_ROWS=12 // columns, KEY_COLUMNS=columns)
    grid = [[{} for _ in range(15)] for _ in range(15)]
    tiles = [standardtaste(side + key, key, background="193958")
             for key in (f"{n:02}" for n in range(1, 9))]
    for i, button in enumerate(tiles, 1):
        button["E"] = [action("AUTO_UPDATE_EVENT", kTxt="${value:_fx_s01_" + f"{i:02}" + "}")]
    tiles.extend([
        standardtaste(side + "title", side),
        standardtaste(side + "start", "Start", action("SET_CUSTOM_STATE_ACTION",
                      kSI=MODE, kPN="FX S01 modus", kSV="AUTO"), background="007F69"),
        standardtaste(side + "stop", "Stop", action("SET_CUSTOM_STATE_ACTION",
                      kSI=MODE, kPN="FX S01 modus", kSV="Start"), background="74344B"),
        standardtaste(side + "main", "Zurück zu Main", action("GOTO_PAGE_ACTION",
                      KEY_PAGE_NAME="\\(main).tml"), background="24556D"),
    ])
    for index, tile in enumerate(tiles):
        grid[index // columns][index % columns] = tile
    obj["BUTTONS"] = grid
    return obj


def event_package(name, mode, high, wide):
    flow = [action("SET_CUSTOM_STATE_ACTION", kSI="$local{state01}",
                   kSV="${value:" + mode + "}")]
    for direction, title in (("1", high), ("2", wide)):
        conditions = [
            dict(vari="$local{DeviceRotationOrientation}", varc="$local{DeviceRotationOrientation}",
                 val=direction, cmp=0, lc=1),
            dict(vari="$local{state01}", varc="$local{state01}", val="AUTO", cmp=0, lc=0),
        ]
        flow.extend([
            action("EXTENDED_IF_STATEMENT", kL=conditions),
            action("GOTO_PAGE_ON_DEVICE_ACTION", kDI="$local{DeviceRotationInstanceName}",
                   kPP="\\" + title + ".tml"),
            action("LOGIC_IF_END_ACTION"),
        ])
    event = dict(name=name, isEnabled=True, event=action("DEVICE_ROTATED_EVENT"),
                 cooldown=0, cooldownflow=[], kQ=-1, flow=flow)
    return dict(events=[compact(dict(name=name, eventObject=event))], states=[])


def create(folder):
    """Der Aufrufer stellt ein leeres Zielverzeichnis bereit."""
    data = dict(pages=[compact(layout("Hoch", 2)), compact(layout("Quer", 4))],
                values=[value(f"{n:02}", "AUS") for n in range(1, 9)] + [value("modus", "Start")],
                flows=[])
    with ZipFile(folder / "seiten.tpz2", "x") as archive:
        for name, body in (("version.json", {"version": 2}), ("data.json", data)):
            archive.writestr(ZipInfo(name), compact(body).encode("utf-8"))
    for filename, event in (
        ("passend.tpe", event_package("FX S01 Drehung je Instanz", MODE, "FX S01 Hoch", "FX S01 Quer")),
        ("fremd.tpe", event_package("FX Fremd Drehung", "_fx_fremd_modus", "FX Fremd Hoch", "FX Fremd Quer")),
    ):
        with (folder / filename).open("x", encoding="utf-8") as file:
            json.dump(event, file, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    OUTPUT.mkdir(parents=True, exist_ok=False)
    create(OUTPUT)
    print(OUTPUT)
