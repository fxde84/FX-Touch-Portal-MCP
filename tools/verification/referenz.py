"""r002 unverändert aus der Referenz im eigenen Arbeitsordner reproduzieren."""
import hashlib
import shutil
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
BASE = "r002"
OUT = ROOT / ".build"
OUT.mkdir(exist_ok=True)
assert OUT.resolve() == OUT
with tempfile.TemporaryDirectory(dir=OUT, prefix="r002-") as tmp:
    work = Path(tmp)
    shutil.copytree(ROOT / "references" / BASE, work, dirs_exist_ok=True)
    evidence = Path("pruefnachweise/uebergang")
    for path in [Path("referenz/r002-entry.json"), evidence / "quellabgleich.json",
                 evidence / "offline-pruefung.json"]:
        # Historische Archivpfade bleiben im Referenzbaum unverändert.
        base = "references" if path.parts[0] == "referenz" else "references/evidence"
        project = Path(base, *path.parts[1:])
        assert (ROOT / project).read_bytes() == (work / path).read_bytes(), path
    sources = json.loads((work / evidence / "quellabgleich.json").read_bytes())
    for item in sources:
        assert hashlib.sha256((work / item["ziel"]).read_bytes()).hexdigest() == item["sha256"]
    report = work / evidence / "offline-pruefung.json"
    old = json.loads(report.read_bytes())
    subprocess.run([sys.executable, "-B", "scripts/pruefen.py"], cwd=work, timeout=30,
                   stdout=subprocess.DEVNULL, check=True)
    result = json.loads(report.read_bytes())
    for key in ("manifest", "profiles", "simulation", "runtime"):
        assert result[key] == old[key], key
    artifact = "fx-testbruecke-r002-vergleich.tpp"
    payload = (work / ".build" / artifact).read_bytes()
    assert hashlib.sha256(payload).hexdigest() == result["sha256"]
    target = OUT / artifact
    if target.is_symlink():
        raise ValueError("Ungültiges Archivziel")
    target.write_bytes(payload)
    print(json.dumps({"base": BASE, "sources": len(sources), "unchanged": True,
                      "simulationMatches": True, "packageMatches": result["sha256"] == old["sha256"],
                      "sha256": result["sha256"], "python": sys.version.split()[0], "node": result["node"]}))
