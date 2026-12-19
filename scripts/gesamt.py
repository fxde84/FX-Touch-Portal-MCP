"""Alle Offline-Prüfungen ohne Installation. Neue Berichte nur unter .build/."""
import os
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / ".build"
OUT.mkdir(exist_ok=True)
if not __debug__ or OUT.resolve() != OUT:
    raise RuntimeError("Prüfungen benötigen aktive Assertions und einen lokalen Buildordner")


def run(*command):
    return subprocess.run(command, cwd=ROOT, timeout=90, check=True, capture_output=True,
                          env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                          encoding="utf-8").stdout.strip()


def temporary():
    return {entry.name for entry in OUT.iterdir()
            if entry.name.startswith(("isolated-", "contract-", "transport-", "simulation-", "r002-"))}


before = temporary()
reference = json.loads(run(sys.executable, "-B", "scripts/referenz.py"))
print("r002 · sechs Quellprüfsummen und Übergangssimulation bestätigt")
run(sys.executable, "-B", "scripts/pruefen.py")
archive = json.loads((OUT / "offline-pruefung.json").read_bytes())
print("r003 · Manifest, Paketinhalt und lokale Simulation geprüft")
run("node", "ausrichtung/test.cjs")
run("node", "ausrichtung/test_live.cjs")
print("r005 · Prüfarchiv, Drehsimulation und isolierter MCP-Leseweg geprüft")
tests = run("node", "--test", "--test-reporter=tap", *sorted(str(p) for p in (ROOT / "tests").glob("*.test.cjs")))
counts = {k: int(v) for k, v in re.findall(r"^# (tests|pass|fail|skipped|todo|cancelled) (\d+)$", tests, re.M)}
assert counts["tests"] == counts["pass"] > 0
print(f'{counts["pass"]} Tests bestanden')
results = json.loads(run("node", "scripts/vergleich.cjs"))
assert not temporary().difference(before), "Neue Testordner verblieben"
print("CLI und MCP stimmen überein. Keine neuen Sitzungsordner.")
report = {"reference": reference, "archive": archive, "tests": counts, "simulation": results,
          "live": {"configuration": "unchanged", "installation": "untested", "desktop": "untested",
                   "independentTarget": "untested", "tablet": "untested"}}
target = OUT / "r004.json"
target.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
print("Bereinigtes Ergebnis in .build/r004.json")
if not reference["packageMatches"]:
    print("r002-Paket weicht ab. Node-Pfad und Paketinhalt vor Übernahme vergleichen.")
