"""Erzeugt einen überprüfbaren Satz synthetischer Eingabedateien für den Editorvergleich."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from beispiele import OUTPUT, create
from pruefen import inspect, require

TARGET = OUTPUT.parent / "s03" / "quelle"
GUEST = TARGET.parent / "s03-gast.zip"
SOURCE_FILES = ("seiten.tpz2", "passend.tpe", "fremd.tpe", "soll.json")


def describe(raw):
    return dict(bytes=len(raw), sha256=sha256(raw).hexdigest())


def prepare(folder):
    folder.mkdir(parents=True, exist_ok=False)
    create(folder)
    expected = folder / "soll.json"
    expected.write_bytes((HERE.parent / "soll.json").read_bytes())
    pages = folder / "seiten.tpz2"
    cases = {
        "matching": inspect(pages, folder / "passend.tpe", expected)["status"],
        "missing": inspect(pages, expected_path=expected)["status"],
        "foreign": inspect(pages, folder / "fremd.tpe", expected)["status"],
        "unknown": inspect(pages)["status"],
    }
    require(cases == dict(matching="passend", missing="fehlend",
                          foreign="fremd", unknown="unbekannt"), "S01: Ausgangsprüfung")
    files = {}
    for path in sorted(folder.iterdir()):
        raw = path.read_bytes()
        files[path.name] = describe(raw)
    manifest = dict(dateien=files, dateipruefung=cases)
    with (folder / "manifest.json").open("x", encoding="utf-8") as file:
        json.dump(manifest, file, ensure_ascii=False, indent=2)
    return manifest


def guest_package(folder, archive_path):
    manifest = json.loads((folder / "manifest.json").read_bytes())
    require(set(manifest["dateien"]) == set(SOURCE_FILES), "S03: Quelldateiliste")
    entries = {}
    for name in SOURCE_FILES:
        raw = (folder / name).read_bytes()
        require(describe(raw) == manifest["dateien"][name], f"S03: Quellabweichung {name}")
        entries["quelle/" + name] = raw
    require(entries["quelle/soll.json"] == (HERE.parent / "soll.json").read_bytes(),
            "S03: Sollvorgabe weicht ab")
    entries["quelle/manifest.json"] = (folder / "manifest.json").read_bytes()
    entries["pruefer/pruefen.py"] = (HERE.parent / "pruefen.py").read_bytes()
    entries["pruefer/soll.json"] = entries["quelle/soll.json"]
    entries["pruefer/editorvergleich/vergleich.py"] = (HERE / "vergleich.py").read_bytes()
    check = dict(dateien={name: describe(raw) for name, raw in entries.items()})
    entries["gast-manifest.json"] = json.dumps(check, ensure_ascii=False, indent=2).encode("utf-8")
    with ZipFile(archive_path, "x") as archive:
        for name, raw in entries.items():
            archive.writestr(ZipInfo(name), raw)
    with ZipFile(archive_path) as archive:
        require(archive.testzip() is None and set(archive.namelist()) == set(entries),
                "S03: Gastpaket")
        require(all(archive.read(name) == raw for name, raw in entries.items()),
                "S03: Gastpaket weicht ab")
    return describe(archive_path.read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gastpaket", action="store_true", help="ZIP aus den geprüften Quelldateien erstellen")
    args = parser.parse_args()
    result = guest_package(TARGET, GUEST) if args.gastpaket else prepare(TARGET)
    print(json.dumps(result, ensure_ascii=False, indent=2))
