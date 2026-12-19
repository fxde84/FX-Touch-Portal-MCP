from pathlib import Path
import binascii
import hashlib
import json
import shutil
import struct
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo
import zlib

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / ".build"
OUT.mkdir(exist_ok=True)
assert OUT.resolve() == ROOT / ".build"

def png_chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", binascii.crc32(kind + data))


# Der PC-Vergleich und das Seitenlabor verwenden weiterhin das exakte r003-Paket.
R003_BASE = ROOT / "references/r003"


def build(revision, report_name):
    reference = json.loads((ROOT / "references/r002-entry.json").read_bytes())
    artifact = OUT / f"fx-testbruecke-{revision}-offline.tpp"
    files = ["core.cjs", "profiles.json", "catalog.cjs", "discord.cjs"]
    if revision == "r005":
        files.append("orientation.cjs")
    sources = ["fxtest/" + name for name in files]
    members = ["fxtest/entry.tp", *sources]
    with TemporaryDirectory(prefix="simulation-", dir=OUT) as temporary:
        work = Path(temporary)
        assert work.parent.resolve() == OUT
        (work / "fxtest").mkdir()
        for filename in ["bauen.cjs", "simulation.cjs", *sources]:
            if revision == "r003":
                data = (R003_BASE / filename).read_bytes()
                (work / filename).write_bytes(data)
            else:
                shutil.copyfile(ROOT / "apps/touch-portal-plugin" / filename, work / filename)
        png = b"\x89PNG\r\n\x1a\n"
        png += png_chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
        png += png_chunk(b"IDAT", zlib.compress(b"\x00\x80\x80\x80\xff"))
        (work / "sample.png").write_bytes(png + png_chunk(b"IEND", b""))
        subprocess.run(["node", "bauen.cjs"], cwd=work, timeout=10, check=True)
        manifest = json.loads((work / "fxtest/entry.tp").read_bytes())
        start_key = "plugin_start_cmd_windows"
        commands = [item.pop(start_key) for item in (reference, manifest)]
        assert all(command.endswith(r'" "%TP_PLUGIN_FOLDER%fxtest\core.cjs"') for command in commands)
        if revision == "r005":
            assert manifest["version"] == 3
            reference["version"] = 3
            action = manifest["categories"][0]["actions"].pop()
            expected = "de.fxde84.fxtest.orientation.observe"
            assert action["id"] == expected and action["type"] == "communicate"
            assert action["data"] == [
                dict(id=expected + ".instance", type="text", label="Instance Name", default=""),
                dict(id=expected + ".orientation", type="text", label="Orientation", default="")
            ]
            rows = action["lines"]["action"][0]["data"]
            assert len(rows) == 2
            for field, row in zip(action["data"], rows):
                assert "{$" + field["id"] + "$}" in row["lineFormat"]
        assert manifest == reference, "Änderung an den bisherigen Profilen"
        with ZipFile(artifact, "w", ZIP_DEFLATED) as archive:
            for member in members:
                archive.writestr(ZipInfo(member, (2026, 12, 14, 0, 0, 0)),
                                 (work / member).read_bytes(), compress_type=ZIP_DEFLATED)
        with ZipFile(artifact) as archive:
            assert archive.testzip() is None and archive.namelist() == members
            assert all(archive.read(member) == (work / member).read_bytes() for member in members)
        result = subprocess.run(["node", "simulation.cjs"], cwd=work, timeout=10, check=True,
                                capture_output=True, encoding="utf-8").stdout.strip()

    report = {
        "node": subprocess.check_output(["node", "--version"], text=True, timeout=10).strip(),
        "manifest": "r002 agrees" if revision == "r003" else "v3, r002 profiles plus orientation.observe",
        "profiles": 5, "simulation": result, "package": artifact.name,
        "revision": revision, "sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
        "members": members, "runtime": "simulated loopback only; no live installation"
    }
    (OUT / report_name).write_text(json.dumps(report, indent=2, ensure_ascii=False) + chr(10), encoding="utf-8")
    return report


build("r003", "offline-pruefung.json")
print(json.dumps(build("r005", "offline-pruefung-r005.json"), ensure_ascii=False))
