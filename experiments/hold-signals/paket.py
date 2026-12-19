"""Reines Beschreibungsarchiv. Kein Autostart und keine ausführbare Datei."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
ID = "de.fxde84.fxhold"
REPORT = HERE.parents[1] / "references/evidence/haltesignale-r001"


def audit(version):
    folder = HERE.parents[1] / ".build/hold-signals"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"FX-Testbruecke-Halten-r{version:03}.tpp"
    src = ((HERE / "r001" if version == 1 else HERE) / "entry.tp").read_bytes()
    action = {"id": ID + ".standard", "name": "H02 Haltesignale messen",
              "type": "communicate", "data": [],
              "lines": {"onhold": [{"language": "default", "data": [
                  {"lineFormat": "H02 Standardtaste halten und loslassen"}]}]}}
    if version == 2:
        action["hasHoldFunctionality"] = True
        action["lines"] = {"action": [{"language": "default", "data": [
            {"lineFormat": "H02 Nur unter Beim Gedrückt-Halten zuordnen"}]}],
            **action["lines"]}
    name = "FX Testbrücke Halten"
    manifest = {"api": 10, "version": version, "id": ID, "name": name, "categories": [
        {"id": ID + ".lab", "name": name, "events": [], "states": [],
         "connectors": [], "actions": [action]}]}
    if src != (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode():
        raise ValueError("manifest")
    binary = BytesIO()
    with ZipFile(binary, "w") as archive:
        entry = ZipInfo("fxhold/entry.tp", (2026, 12, 15, 0, 0, 0))
        entry.create_system = 0
        archive.writestr(entry, src)
    if not target.exists():
        with target.open("xb") as f:
            f.write(binary.getvalue())
    raw = target.read_bytes()
    if raw != binary.getvalue():
        raise ValueError("archive")
    with ZipFile(BytesIO(raw)) as archive:
        if archive.namelist() != ["fxhold/entry.tp"] or archive.read("fxhold/entry.tp") != src:
            raise ValueError("members")
    return {"source": "archive", "id": ID, "version": version, "api": 10,
            "action": action["id"], "onlyOnHold": version == 1, "autoStart": False,
            "members": ["fxhold/entry.tp"], "sha256": sha256(raw).hexdigest(),
            "entrySha256": sha256(src).hexdigest(), "installed": None, "phone": None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for version, filename in [(1, "paket.json"), (2, "paket-v2.json")]:
        result = audit(version)
        if args.check:
            if json.loads((REPORT / filename).read_bytes()) != result:
                raise SystemExit("Abweichender Paketbeleg")
            print(f"H02 v{version} OK | eine Aktionsbeschreibung | kein Startbefehl")
        else:
            print(json.dumps(result, indent=2))
