"""Reproduzierbare PC-Prüfung ohne Geräte-, Installations- oder Profilzugriff."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / ".build"
REPORTS = ROOT / "references/evidence"
PY = (sys.executable, "-B")


def verify(ok, reason):
    if not ok:
        raise SystemExit(reason)


def run(*args, timeout=60):
    process = subprocess.run(args, cwd=ROOT, timeout=timeout, capture_output=True,
                             env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    if process.returncode:
        sys.stderr.write(process.stderr.decode("utf-8", errors="replace"))
        raise SystemExit("Einzelprüfung fehlgeschlagen: " + " ".join(args[1:]))
    return process.stdout


def reference(name):
    return json.loads((REPORTS / (name + ".json")).read_bytes())


def session_dirs():
    return {p.name for p in OUT.iterdir() if p.is_dir() and p.name.startswith(
        ("isolated-", "contract-", "transport-", "simulation-", "r002-", "pluginprobe-"))}


def audit():
    verify(__debug__ and OUT.resolve() == OUT, "Buildordner oder Python-Modus prüfen")
    OUT.mkdir(exist_ok=True)
    before = session_dirs()
    run(*PY, "scripts/gesamt.py", timeout=600)
    report = json.loads((OUT / "gesamt.json").read_bytes())
    original = reference("r004/offline")
    verify(report["archives"]["r003"] == original["archive"], "r003-Prüfpaket weicht ab")
    previous = original["simulation"]
    simulation = report["simulation"]
    for key in ("transport", "cliMatches", "states", "cases", "errors"):
        verify(simulation[key] == previous[key], "Abweichung im Vergleich " + key)
    verify(simulation["status"] == {**previous["status"], "version": report["version"]},
           "Geänderter Rundlauf")
    verify(simulation["connection"] == {**simulation["status"], "roundtrip": "untested"},
           "Status mit Seiteneffekt")
    tools = previous["tools"].copy()
    tools.insert(1, "run_connection_test")
    tools.append("get_capabilities")
    verify(simulation["tools"] == tools, "Werkzeugliste weicht ab")
    verify([tool["name"] for tool in simulation["capabilities"]["tools"]] == tools, "Katalog weicht ab")
    old, current = (dict(item["reference"]) for item in (original, report))
    python = current.pop("python")
    old.pop("python")
    old["base"] = "r002"
    verify(old == current, "r002-Referenz weicht ab")
    run("node", "experiments/page-lab/editor-test.cjs", "--check")
    navigation = reference("r004/editor-navigation")
    values = reference("wert-r001/offline")
    hold = reference("plugin-r001/halten")
    # Nur die drei fest registrierten Labordateien. Abweichende Dateien bleiben unangetastet.
    lab = ROOT / "experiments/page-lab/testseite"
    verify(lab.resolve() == lab, "Pfad des Seitenlabors prüfen")
    for build in ("bauen", "standardtaste", "wertprobe"):
        run(*PY, f"experiments/page-lab/testseite/{build}.py")
    run(*PY, "experiments/page-lab/testseite/inventar.py", "--check")
    inventory = reference("plugin-r001/inventar")
    archives = [reference(p) for p in ("testseite-r001/offline", "testseite-r001/standardtaste",
                                       "wert-r001/archiv")]
    ping = json.loads(run("node", "tools/verification/pluginprobe.cjs", "--simulation"))
    verify(ping == reference("plugin-r001/ping"), "Ping-Vergleich weicht ab")
    poll = json.loads(run("node", "tools/verification/abfrageprobe.cjs", "--simulation"))
    previous = reference("plugin-r001/abfragebetrieb")
    for key in ("profile", "policy", "virtualPause", "processes", "calls", "cleanup", "passed"):
        verify(poll[key] == previous[key], "Abfragebetrieb weicht ab")
    for actual, expected in zip(poll["results"], previous["results"], strict=True):
        for key in ("processNumber", "fault", "result", "playback", "nextGapMs"):
            verify(actual[key] == expected[key], "Abfragefolge weicht ab")
    verify(session_dirs() == before, "Sitzungsordner verblieben")
    return {
        "source": "archive-and-simulation", "live": False, "phone": None,
        "runtime": {"node": current["node"], "python": python},
        "r002Matches": True, "r003Matches": True, "tests": report["tests"],
        "main": {"matchesR004Cases": True, "cases": len(report["simulation"]["cases"]),
                 "tools": len(report["simulation"]["tools"])},
        "editor": {"navigation": len(navigation["attempts"]) + len(navigation["controls"]),
                   "values": len(values["values"]), "hold": len(hold["attempts"]),
                   "callsPerClient": sum(x["calls"] for x in (navigation, values, hold))},
        "archives": {"tpz2": len(archives), "controls": sum(len(a["rejected"]) for a in archives),
                     "inventoryControls": len(inventory["rejected"])},
        "ping": {test["revision"]: {"passed": test["passed"], "cases": len(test["rows"])}
                 for test in (ping["old"], ping["current"])},
        "poll": {"processes": poll["processes"], "calls": poll["calls"], "passed": poll["passed"]},
        "cleanup": True, "longRun": "separate"
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = audit()
    if args.check:
        expected = reference("plugin-r001/pc")
        verify(result["runtime"]["python"].startswith("3.12."), "Python 3.12 erforderlich")
        # Der Python-Patchstand ist dokumentiert. Alle Archivprüfsummen müssen trotzdem stimmen.
        verify(result["runtime"]["node"] == expected["runtime"]["node"], "Node-Version weicht ab")
        # r004 hatte fünf Werkzeuge und weniger Tests. Die Referenz bleibt unverändert.
        verify(result["tests"]["pass"] == result["tests"]["tests"] >= expected["tests"]["tests"],
               "Fehlende Testfälle")
        verify(result["main"]["cases"] == expected["main"]["cases"], "Andere Fallzahl")
        for key in expected.keys() - {"runtime", "main", "tests"}:
            verify(result[key] == expected[key], "PC-Beleg weicht ab bei " + key)
        print("PC-Prüfung bestanden | Offline-Beleg bestätigt | Dauerlauf separat")
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False))
