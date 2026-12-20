import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from beispiele import create, OUTPUT
from pruefen import inspect

SOLL = Path(__file__).with_name("soll.json")


class Paketabhaengigkeiten(unittest.TestCase):
    def setUp(self):
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        folder = TemporaryDirectory(dir=OUTPUT.parent, prefix="s01-test-")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        create(self.root)
        self.pages = self.root / "seiten.tpz2"
        self.event = self.root / "passend.tpe"

    def changed_page(self, index, **changes):
        with ZipFile(self.pages) as archive:
            version = archive.read("version.json")
            data = json.loads(archive.read("data.json"))
        page = json.loads(data["pages"][index])
        page.update(changes)
        data["pages"][index] = json.dumps(page)
        changed = self.root / "geaendert.tpz2"
        with ZipFile(changed, "w") as archive:
            archive.writestr("version.json", version)
            archive.writestr("data.json", json.dumps(data))
        return changed

    def test_ungueltige_rastermasse(self):
        for index, title in enumerate(("FX S01 Hoch", "FX S01 Quer")):
            for field in ("KEY_ROWS", "KEY_COLUMNS"):
                for value in (-1, 0, None, 1.5, 2.0, "2", True, False, 16):
                    with self.subTest(seite=title, feld=field, wert=value):
                        changed = self.changed_page(index, **{field: value})
                        with self.assertRaises(ValueError) as error:
                            inspect(changed, self.event, SOLL)
                        self.assertIn(title, str(error.exception))
                        self.assertIn(field, str(error.exception))

    def test_ungueltige_rasterstruktur(self):
        grid = [[{} for _ in range(15)] for _ in range(15)]
        for name, buttons in (
            ("null", None),
            ("objekt", {}),
            ("zu_wenig_zeilen", grid[:5]),
            ("unvollstaendige_matrix", grid[:14]),
            ("zu_viele_zeilen", grid + [grid[0]]),
            ("zu_wenig_spalten", [grid[0][:1], *grid[1:]]),
            ("unvollstaendige_zeile", [*grid[:14], grid[14][:14]]),
            ("zu_viele_spalten", [grid[0] + [{}], *grid[1:]]),
            ("zeile_kein_array", [{"0": {}}, *grid[1:]]),
            ("zelle_kein_objekt", [[None, *grid[0][1:]], *grid[1:]]),
        ):
            with self.subTest(fall=name):
                changed = self.changed_page(0, BUTTONS=buttons)
                with self.assertRaises(ValueError) as error:
                    inspect(changed, self.event, SOLL)
                self.assertIn("FX S01 Hoch", str(error.exception))
                self.assertIn("BUTTONS", str(error.exception))

    def test_gueltige_rastergrenzen(self):
        with ZipFile(self.pages) as archive:
            data = json.loads(archive.read("data.json"))
        page = json.loads(data["pages"][0])
        grid = page["BUTTONS"]
        row, col = page["KEY_ROWS"] - 1, page["KEY_COLUMNS"] - 1
        grid[0][0], grid[row][col] = grid[row][col], {}
        for size in (1, 15):
            with self.subTest(mass=size):
                changed = self.changed_page(0, KEY_ROWS=size, KEY_COLUMNS=size, BUTTONS=grid)
                report = inspect(changed, self.event, SOLL)
                self.assertEqual(report["status"], "passend")
                self.assertEqual(report["abweichungen"], [])

    def test_rasterfehler_kommandozeile(self):
        changed = self.changed_page(0, KEY_ROWS=-1)
        command = [sys.executable, "-B", str(SOLL.with_name("pruefen.py")), str(changed)]
        for options in ([], ["--tpe", str(self.event), "--soll", str(SOLL)]):
            with self.subTest(optionen=options):
                result = subprocess.run(command + options, capture_output=True, check=False)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")
                self.assertIn(b"Dateipr", result.stderr)
                self.assertIn(b"FX S01 Hoch", result.stderr)
                self.assertIn(b"KEY_ROWS", result.stderr)

    def test_passendes_tpe(self):
        report = inspect(self.pages, self.event, SOLL)
        self.assertEqual(report["status"], "passend")
        self.assertEqual(report["abweichungen"], [])
        self.assertEqual(set(report["seiten"]), {"\\FX S01 Hoch.tml", "\\FX S01 Quer.tml"})
        self.assertEqual(len(report["werte"]), 9)

        # Gegenprobe: Der Rückweg wird nur innerhalb des sichtbaren Rasters anerkannt.
        with ZipFile(self.pages) as archive:
            version = archive.read("version.json")
            data = json.loads(archive.read("data.json"))
        for index in range(2):
            with self.subTest(seite=index):
                copy = dict(data, pages=data["pages"].copy())
                page = json.loads(copy["pages"][index])
                row = page["KEY_ROWS"] - 1
                col = page["KEY_COLUMNS"] - 1
                page["BUTTONS"][14][14] = page["BUTTONS"][row][col]
                page["BUTTONS"][row][col] = {}
                copy["pages"][index] = json.dumps(page)
                bad = self.root / f"rueckweg-{index}.tpz2"
                with ZipFile(bad, "x") as archive:
                    archive.writestr("version.json", version)
                    archive.writestr("data.json", json.dumps(copy))
                result = inspect(bad, self.event, SOLL)
                self.assertEqual(result["status"], "abweichend")
                self.assertIn(page["KEY_TITLE"], " ".join(result["abweichungen"]))
                self.assertIn("Rückweg", " ".join(result["abweichungen"]))

        copy = dict(data, values=data["values"][:-1])
        bad = self.root / "fehlender-moduswert.tpz2"
        with ZipFile(bad, "x") as archive:
            archive.writestr("version.json", version)
            archive.writestr("data.json", json.dumps(copy))
        result = inspect(bad, self.event, SOLL)
        self.assertEqual(result["status"], "abweichend")
        self.assertIn("Wert-ID fehlt: _fx_s01_modus", result["abweichungen"])

    def test_fehlendes_tpe(self):
        report = inspect(self.pages, expected_path=SOLL)
        self.assertEqual(report["status"], "fehlend")
        self.assertEqual(report["ereignisse"], [])
        self.assertEqual(report["abweichungen"], ["Ereignis fehlt: FX S01 Drehung je Instanz"])

    def test_fremdes_tpe(self):
        report = inspect(self.pages, self.root / "fremd.tpe", SOLL)
        self.assertEqual(report["status"], "fremd")
        details = "\n".join(report["abweichungen"])
        for field in ("FX S01 Drehung je Instanz", "FX Fremd Drehung", "_fx_fremd_modus",
                      "Orientation 1 Seitenziel", "Orientation 2 Seitenziel"):
            self.assertIn(field, details)

        # Gleicher Name genügt nicht: die betroffene konkrete Bindung muss stimmen.
        data = json.loads(self.event.read_bytes())
        for index, key, wrong, label in (
            (0, "kSV", "${value:_fx_fremd_modus}", "Moduswert"),
            (2, "kDI", "feste Instanz", "Orientation 1 Instanz"),
            (5, "kPP", "\\FX S01 Hoch.tml", "Orientation 2 Seitenziel"),
        ):
            with self.subTest(zuordnung=label):
                entry = json.loads(data["events"][0])
                entry["eventObject"]["flow"][index][key] = wrong
                bad = self.root / f"falsche-bindung-{index}.tpe"
                bad.write_text(json.dumps(dict(data, events=[json.dumps(entry)])), encoding="utf-8")
                result = inspect(self.pages, bad, SOLL)
                self.assertEqual(result["status"], "abweichend")
                self.assertIn(label, " ".join(result["abweichungen"]))

    def test_ohne_sollvorgabe(self):
        for path in (None, self.event, self.root / "fremd.tpe"):
            with self.subTest(tpe=path):
                report = inspect(self.pages, path)
                self.assertEqual(report["status"], "unbekannt")
                self.assertIn("Keine Sollvorgabe", report["hinweis"])
                self.assertEqual(len(report["werte"]), 9)


if __name__ == "__main__":
    unittest.main(verbosity=2)
