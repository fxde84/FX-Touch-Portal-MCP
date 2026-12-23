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
    process = subprocess.run(command, cwd=ROOT, timeout=150, stdout=subprocess.PIPE,
                          env={**os.environ, "PYTHONIOENCODING": "utf-8", "FX_TP_PYTHON": sys.executable},
                          encoding="utf-8")
    if process.returncode:
        if "--test-reporter=tap" in command:
            print(process.stdout, file=sys.stderr)
        process.check_returncode()
    return process.stdout.strip()


def temporary():
    return {entry.name for entry in OUT.iterdir()
            if entry.name.startswith(("labor-", "orientation-", "isolated-", "contract-", "transport-", "simulation-", "r002-"))}


before = temporary()
reference = json.loads(run(sys.executable, "-B", "tools/verification/referenz.py"))
print("r002 · sechs Quellprüfsummen und Übergangssimulation bestätigt")
run(sys.executable, "-B", "tools/verification/pruefen.py")
archives = {rev: json.loads((OUT / file).read_bytes()) for rev, file in
            [("r003", "offline-pruefung.json"), ("r005", "offline-pruefung-r005.json")]}
assert all(item["revision"] == rev for rev, item in archives.items())
run(sys.executable, "-B", "experiments/page-lab/pakete.py")
print("r003 · Manifest, Paketinhalt und lokale Simulation geprüft")
run("node", "modules/orientation/tests/test.cjs")
run("node", "modules/orientation/tests/test_live.cjs")
print("r005 · Prüfarchiv, Drehsimulation und isolierter MCP-Leseweg geprüft")
tests = run("node", "--test", "--test-reporter=tap",
            *sorted(str(p) for p in (ROOT / "tests").glob("*.test.cjs")),
            "modules/connection/tool-status.test.cjs", "modules/connection/read-status.test.cjs",
            "experiments/background/seitenstand/test.cjs",
            "experiments/background/seitenstand/mcp.test.cjs", "experiments/page-lab/abhaengigkeiten/mcp.test.cjs",
            "modules/fachmodule/service.test.cjs")
counts = {k: int(v) for k, v in re.findall(r"^# (tests|pass|fail|skipped|todo|cancelled) (\d+)$", tests, re.M)}
assert counts["tests"] == counts["pass"] > 0
print(f'{counts["pass"]} Tests bestanden')
run(sys.executable, "-B", "experiments/page-lab/abhaengigkeiten/test_abhaengigkeiten.py")
run(sys.executable, "-B", "experiments/page-lab/abhaengigkeiten/test_mcp_szenario.py")
print("Paketabhängigkeiten geprüft")
run(sys.executable, "-B", "experiments/page-lab/abhaengigkeiten/editorvergleich/test_vergleich.py")
print("Editor-Exportvergleich geprüft")
run(sys.executable, "-B", "experiments/page-lab/abhaengigkeiten/editorvergleich/test_wertlieferung.py")
print("Lokale Wertlieferprüfung geprüft")
run(sys.executable, "-B", "experiments/background/seitenstand/desktop/test_leseprobe.py")
print("Passive Seitenleseprobe geprüft")
run("node", "--test", "experiments/display/test_hg09_storage_reader.cjs")
run("node", "experiments/display/test_hg09_storage.cjs")
print("Befristete Speicherleseprobe geprüft")
modules = json.loads(run("node", "tools/verification/fachmodule.cjs", sys.executable))
print("Gemeinsame Offline-Prüfung der Fachmodule bestanden")
results = json.loads(run("node", "tools/verification/vergleich.cjs"))
assert not temporary().difference(before), "Neue Testordner verblieben"
print("CLI und MCP stimmen überein. Keine neuen Sitzungsordner.")
labor = json.loads(run(sys.executable, "-B", "tools/verification/labor.py"))
print(f"{len(labor)} Labor- und Browser-Schritte bestanden")
checks = [
    ["experiments/page-lab/test.cjs"], ["experiments/page-lab/editor-test.cjs", "--check"],
    ["experiments/hold-signals/test.cjs", "--check"], ["experiments/background/test.cjs", "--check"],
    ["experiments/background/host-test.cjs", "--check"], ["experiments/background/mcp-test.cjs", "--check"],
    ["experiments/background/serien-test.cjs", "--stdio"]
]
for command in checks:
    run("node", *command)
    print(command[0], "bestanden", flush=True)
assert not temporary().difference(before), "Neue Testordner verblieben"
version = json.loads((ROOT / "package.json").read_bytes())["version"]
report = {"version": version, "labor": labor, "checks": checks, "modules": modules,
          "additionalChecks": ["editor-export-comparison", "value-delivery", "passive-page-reader", "storage-reader", "storage-probe"],
          "reference": reference, "archives": archives, "tests": counts, "simulation": results,
          "live": {"configuration": "unchanged", "installation": "untested", "desktop": "untested",
                   "independentTarget": "untested", "tablet": "untested"}}
target = OUT / "gesamt.json"
target.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
print("Bereinigtes Ergebnis in .build/gesamt.json")
if not reference["packageMatches"]:
    print("r002-Paket weicht ab. Node-Pfad und Paketinhalt vor Übernahme vergleichen.")
