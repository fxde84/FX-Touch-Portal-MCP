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

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / ".build"
OUT.mkdir(exist_ok=True)
assert OUT.resolve() == ROOT / ".build"

def png_chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", binascii.crc32(kind + data))

reference = json.loads((ROOT / "referenz/r002-entry.json").read_bytes())
artifact = OUT / "fx-testbruecke-r002-vergleich.tpp"
with TemporaryDirectory(prefix="simulation-", dir=OUT) as temporary:
    work = Path(temporary)
    assert work.parent.resolve() == OUT
    shutil.copytree(ROOT / "fxtest", work / "fxtest")
    for filename in ("bauen.cjs", "simulation.cjs"):
        shutil.copyfile(ROOT / filename, work / filename)
    png = b"\x89PNG\r\n\x1a\n"
    png += png_chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
    png += png_chunk(b"IDAT", zlib.compress(b"\x00\x80\x80\x80\xff"))
    (work / "sample.png").write_bytes(png + png_chunk(b"IEND", b""))
    subprocess.run(["node", "bauen.cjs"], cwd=work, timeout=10, check=True)
    manifest = json.loads((work / "fxtest/entry.tp").read_bytes())
    start_key = "plugin_start_cmd_windows"
    commands = [item.pop(start_key) for item in (reference, manifest)]
    assert all(command.endswith(r'" "%TP_PLUGIN_FOLDER%fxtest\core.cjs"') for command in commands)
    assert manifest == reference, "r002 manifest diverged beyond the Node executable path"
    members = ["fxtest/" + name for name in ("entry.tp", "core.cjs", "profiles.json")]
    with ZipFile(artifact, "w", ZIP_DEFLATED) as archive:
        for member in members:
            archive.writestr(ZipInfo(member, (2026, 12, 14, 0, 0, 0)),
                             (work / member).read_bytes(), compress_type=ZIP_DEFLATED)
    with ZipFile(artifact) as archive:
        assert archive.testzip() is None and archive.namelist() == members
        assert all(archive.read(member) == (work / member).read_bytes() for member in members)
    result = subprocess.run(["node", "simulation.cjs"], cwd=work, timeout=10, check=True,
                            capture_output=True, encoding="utf-8").stdout.strip()

sha256 = hashlib.sha256(artifact.read_bytes()).hexdigest()
report = {"node": subprocess.run(["node", "--version"], check=True, timeout=10,
                                 capture_output=True, text=True).stdout.strip(),
          "manifest": "r002 agrees", "profiles": 5, "simulation": result, "package": artifact.name,
          "sha256": sha256, "identical_to_archived_package": sha256 == "d9dc3875e70a81a57ade2d742107946c23507925be3caff46a5f7ec03ea161f8",
          "runtime": "simulated loopback only; no live installation"}
(ROOT / "pruefnachweise/uebergang/offline-pruefung.json").write_text(
    json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(json.dumps(report, ensure_ascii=False))
