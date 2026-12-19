"""Paketgeneratoren nur in einer frischen Arbeitskopie ausführen."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def verify():
    if not __debug__:
        raise RuntimeError("Aktive Assertions erforderlich")
    out = ROOT / ".build"
    out.mkdir(exist_ok=True)
    if out.resolve() != out:
        raise RuntimeError("Ungültiges Ausgabeverzeichnis")
    with tempfile.TemporaryDirectory(dir=out, prefix="labor-") as tmp:
        work = Path(tmp)
        # Nur versionierte Quellen und Testdaten, keine bestehenden Gerätearchive.
        paths = subprocess.check_output(["git", "ls-files", "-z", "--", "ausrichtung", "hg",
                                        "seitenlabor", "modules", "fxtest", "pruefnachweise",
                                        "hintergrund", "referenz"], cwd=ROOT).decode().split("\0")
        for path in filter(None, paths):
            target = work / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / path, target)
        (work / ".build").mkdir()
        # Windows kann TEMP im 8.3-Format liefern. Tests benötigen den kanonischen Pfad.
        scratch = str((work / ".build").resolve(strict=True))
        env = {**os.environ, "TEMP": scratch, "TMP": scratch, "TMPDIR": scratch}
        steps = []

        def run(script, *args):
            cmd = [sys.executable, "-B", script] if script.endswith(".py") else ["node", script, sys.executable]
            subprocess.run([*cmd, *args], cwd=work, env=env, check=True, timeout=60, stdout=subprocess.DEVNULL)
            steps.append(script)

        for name in ("bauen", "standardtaste", "wertprobe", "halteprobe", "sichtprobe"):
            run(f"seitenlabor/testseite/{name}.py")
            test = "pruefen" if name == "bauen" else name + "_test"
            run(f"seitenlabor/testseite/{test}.py", "--check")
        run("seitenlabor/testseite/navigation_test.py")
        for test in sorted((work / "hg").glob("test_*.py")):
            run("hg/" + test.name)
        run("ausrichtung/pakete.py")
        run("ausrichtung/tasten_r009.py")
        for test in sorted((work / "ausrichtung").glob("test_*.py")):
            if test.name != "test_export_r008.py":
                run("ausrichtung/" + test.name)
        for script in ("hg/test_ansichten.cjs", "hg/test_ausrichtung.cjs", "ausrichtung/browser.cjs",
                       "ausrichtung/test_web_r002.cjs", "ausrichtung/test_zustand_r003.cjs"):
            run(script)
        return steps


if __name__ == "__main__":
    import json
    print(json.dumps(verify()))
