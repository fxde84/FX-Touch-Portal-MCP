"""Fester Python-Einstieg für die synthetischen S02-Prüffälle."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
# Python -I lädt keine Module aus dem Arbeitsverzeichnis.
sys.path.insert(0, str(HERE))
from beispiele import create
from pruefen import inspect

SCENARIOS = {
    "matching": ("passend.tpe", True),
    "missing": (None, True),
    "foreign": ("fremd.tpe", True),
    "unknown": (None, False),
    "invalid-raster": ("passend.tpe", True),
}


def invalid_raster(source, target):
    with ZipFile(source) as archive:
        version = archive.read("version.json")
        data = json.loads(archive.read("data.json"))
    page = json.loads(data["pages"][0])
    page["KEY_ROWS"] = -1
    data["pages"][0] = json.dumps(page)
    with ZipFile(target, "x") as archive:
        archive.writestr("version.json", version)
        archive.writestr("data.json", json.dumps(data))


def run(scenario, folder):
    if scenario not in SCENARIOS:
        raise ValueError("Unbekanntes Szenario")
    filename, use_expected = SCENARIOS[scenario]
    create(folder)
    pages = folder / "seiten.tpz2"
    event = folder / filename if filename else None
    expected = HERE / "soll.json" if use_expected else None
    if scenario == "invalid-raster":
        bad = folder / "ungueltiges-raster.tpz2"
        invalid_raster(pages, bad)
        try:
            inspect(bad, event, expected)
        except ValueError as error:
            if "FX S01 Hoch.tml: KEY_ROWS" in str(error):
                return {"valid": False, "error": "invalid-package"}
            raise
        raise RuntimeError("Das ungültige Raster wurde akzeptiert")
    return {"valid": True, "scenario": scenario, "report": inspect(pages, event, expected)}


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in SCENARIOS:
        raise SystemExit(2)
    # Der Aufrufer erstellt ein leeres temporäres Arbeitsverzeichnis und
    # bereinigt es auch bei einem erzwungenen Prozessende.
    print(json.dumps(run(sys.argv[1], Path.cwd())))
