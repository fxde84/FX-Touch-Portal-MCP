from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from vorbereiten import TARGET, guest_package, prepare
from vergleich import compare


class Editorvergleich(unittest.TestCase):
    def setUp(self):
        TARGET.parent.parent.mkdir(parents=True, exist_ok=True)
        tmp = TemporaryDirectory(dir=TARGET.parent.parent, prefix="s03-test-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "quelle"
        self.manifest = prepare(self.source)
        self.pages = self.source / "seiten.tpz2"
        self.expected = self.source / "soll.json"
        self.event = self.source / "passend.tpe"
        with ZipFile(self.pages) as archive:
            self.version = archive.read("version.json")
            self.data = json.loads(archive.read("data.json"))

    def export(self, filename, data):
        path = self.root / filename
        with ZipFile(path, "x") as archive:
            archive.writestr("version.json", self.version)
            archive.writestr("data.json", json.dumps(data))
        return path

    def change_page(self, filename, change, index=0):
        data = deepcopy(self.data)
        page = json.loads(data["pages"][index])
        change(page)
        data["pages"][index] = json.dumps(page)
        return self.export(filename, data)

    def test_quelle_und_manifest(self):
        self.assertEqual(self.manifest["dateipruefung"], dict(
            matching="passend", missing="fehlend", foreign="fremd", unknown="unbekannt"))
        self.assertEqual(set(self.manifest["dateien"]), {"seiten.tpz2", "passend.tpe", "fremd.tpe", "soll.json"})
        for name, info in self.manifest["dateien"].items():
            raw = (self.source / name).read_bytes()
            self.assertEqual(info, dict(bytes=len(raw), sha256=sha256(raw).hexdigest()))
        with self.assertRaises(FileExistsError):
            prepare(self.source)

    def test_eigenstaendiges_gastpaket(self):
        package = self.root / "s03-gast.zip"
        guest_package(self.source, package)
        guest = self.root / "gast"
        guest.mkdir()
        with ZipFile(package) as archive:
            archive.extractall(guest)
        manifest = json.loads((guest / "gast-manifest.json").read_bytes())
        for name, info in manifest["dateien"].items():
            raw = (guest / name).read_bytes()
            self.assertEqual(info, dict(bytes=len(raw), sha256=sha256(raw).hexdigest()))
        exported = guest / "export.tpz2"
        exported.write_bytes((guest / "quelle/seiten.tpz2").read_bytes())
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", "pruefer/editorvergleich/vergleich.py",
             "quelle/seiten.tpz2", "export.tpz2", "--tpe", "quelle/passend.tpe",
             "--soll", "quelle/soll.json"],
            cwd=guest, capture_output=True, encoding="utf-8", timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["paket"]["status"], "passend")

        (self.source / "fremd.tpe").write_text("abweichend", encoding="utf-8")
        bad = self.root / "abweichend.zip"
        with self.assertRaisesRegex(ValueError, "Quellabweichung fremd.tpe"):
            guest_package(self.source, bad)
        self.assertFalse(bad.exists())

    def test_vier_paketzustaende_ohne_editorbehauptung(self):
        exported = self.export("gemeinsam.tpz2", self.data)
        for event, expected, status in (
            (self.event, self.expected, "passend"),
            (None, self.expected, "fehlend"),
            (self.source / "fremd.tpe", self.expected, "fremd"),
            (None, None, "unbekannt"),
            (self.event, None, "unbekannt"),
        ):
            with self.subTest(status=status, event=event):
                result = compare(self.pages, [exported], event, expected)
                self.assertEqual(result["paket"]["status"], status)
                self.assertEqual(result["editorbestand"], "ungeprüft")
                self.assertTrue(result["struktur"]["gleich"])
                self.assertEqual(len(result["main"]), 2)
                self.assertTrue(all(entry["direkt"] for entry in result["main"].values()))
                self.assertEqual(result["readout"], dict(referenzen=16, fehlende_definitionen={}))

    def test_readout_referenzen_ohne_exportierte_wertdefinitionen(self):
        # Synthetische Gegenprobe zum beobachteten Editor-Export: Beide Seiten
        # behalten ihre Readout-Referenzen, nur der Moduswert wird mitgeliefert.
        data = deepcopy(self.data)
        data["values"] = [value for value in data["values"]
                          if value["STATE_ID"] == "_fx_s01_modus"]
        exported = self.export("nur-modus.tpz2", data)
        for event, expected, status in (
            (None, self.expected, "fehlend"),
            (self.event, self.expected, "abweichend"),
            (None, None, "unbekannt"),
        ):
            with self.subTest(status=status):
                result = compare(self.pages, [exported], event, expected)
                self.assertEqual(result["paket"]["status"], status)
                self.assertEqual(result["paket"]["werte"], ["_fx_s01_modus"])
                self.assertEqual(result["readout"]["referenzen"], 16)
                missing = result["readout"]["fehlende_definitionen"]
                self.assertEqual(set(missing), {f"_fx_s01_{n:02}" for n in range(1, 9)})
                for key, entries in missing.items():
                    self.assertEqual({entry["seite"] for entry in entries},
                                     {"\\FX S01 Hoch.tml", "\\FX S01 Quer.tml"})
                    self.assertEqual([entry["taste"] for entry in entries], [key[-2:], key[-2:]])
                    self.assertIn(f"Readout-Wertdefinition fehlt im vorgelegten Export: {key}",
                                  result["struktur"]["abweichungen"])
                self.assertFalse(result["struktur"]["gleich"])
                self.assertTrue(all(entry["direkt"] for entry in result["main"].values()))
                self.assertEqual(result["editorbestand"], "ungeprüft")

        # Der Bezug ist erfüllt, wenn die Definition im zweiten Export derselben
        # Lieferung vorliegt. Es wird nur der gemeinsame Dateibestand bewertet.
        high = self.export("hoch-nur-modus.tpz2", dict(data, pages=[data["pages"][0]]))
        wide = self.export("quer-mit-werten.tpz2", dict(self.data, pages=[self.data["pages"][1]]))
        combined = compare(self.pages, [high, wide], self.event, self.expected)
        self.assertEqual(combined["readout"], dict(referenzen=16, fehlende_definitionen={}))
        self.assertEqual(combined["paket"]["status"], "passend")

    def test_zwei_einzelexporte_mit_gemeinsamen_werten(self):
        high, wide = [self.export(f"getrennt-{index}.tpz2",
                                  dict(self.data, pages=[self.data["pages"][index]]))
                      for index in range(2)]
        result = compare(self.pages, [wide, high], self.event, self.expected)
        self.assertEqual(result["paket"]["status"], "passend")
        self.assertTrue(result["struktur"]["gleich"])
        self.assertEqual(len(result["paket"]["werte"]), 9)
        self.assertEqual(len(result["exporte"]), 2)

        missing = compare(self.pages, [high], self.event, self.expected)
        self.assertEqual(missing["paket"]["status"], "abweichend")
        self.assertFalse(missing["struktur"]["gleich"])
        self.assertIn("Seitenziel fehlt: \\FX S01 Quer.tml", missing["struktur"]["abweichungen"])

    def test_abweichende_wertdefinition_und_doppelte_seite(self):
        high = self.export("hoch.tpz2", dict(self.data, pages=[self.data["pages"][0]]))
        data = deepcopy(self.data)
        data["pages"] = [data["pages"][1]]
        data["values"][-1]["STATE_DEFAULT_VALUE"] = "AUTO"
        wide = self.export("quer.tpz2", data)
        conflict = compare(self.pages, [high, wide], self.event, self.expected)
        self.assertEqual(conflict["paket"]["status"], "abweichend")
        self.assertIn("Wertdefinition zwischen Exporten abweichend: _fx_s01_modus",
                      conflict["struktur"]["abweichungen"])
        repeated = self.export("nochmals-hoch.tpz2", dict(self.data, pages=[self.data["pages"][0]]))
        result = compare(self.pages, [high, repeated], self.event, self.expected)
        self.assertIn("Seitenziel in mehreren Exporten: \\FX S01 Hoch.tml",
                      result["struktur"]["abweichungen"])

    def test_main_rueckweg_und_zusatzfelder(self):
        def action(page):
            return page["BUTTONS"][page["KEY_ROWS"] - 1][page["KEY_COLUMNS"] - 1]["A"][0]

        def hidden(page):
            row, col = page["KEY_ROWS"] - 1, page["KEY_COLUMNS"] - 1
            page["BUTTONS"][14][14] = page["BUTTONS"][row][col]
            page["BUTTONS"][row][col] = {}

        def wrong_target(page):
            action(page)["KEY_PAGE_NAME"] = "\\FX S01 Quer.tml"

        def disabled(page):
            action(page)["kIEn"] = False

        def non_boolean(page):
            action(page)["kIEn"] = 1

        for index, title in enumerate(("\\FX S01 Hoch.tml", "\\FX S01 Quer.tml")):
            for name, mutation in (("unsichtbar", hidden), ("falsch", wrong_target), ("inaktiv", disabled),
                                   ("kein-boolean", non_boolean)):
                with self.subTest(seite=title, mutation=name):
                    exported = self.change_page(f"{name}-{index}.tpz2", mutation, index)
                    result = compare(self.pages, [exported], self.event, self.expected)
                    self.assertFalse(result["main"][title]["direkt"])
                    self.assertFalse(result["struktur"]["gleich"])
                    self.assertEqual(result["paket"]["status"], "abweichend")

        def metadata(page):
            action(page)["S03_TEST_ZUSATZ"] = False

        extra = self.change_page("zusatzfeld.tpz2", metadata)
        result = compare(self.pages, [extra], self.event, self.expected)
        self.assertTrue(result["main"]["\\FX S01 Hoch.tml"]["direkt"])
        self.assertEqual(result["main"]["\\FX S01 Hoch.tml"]["zusatzfelder"], ["S03_TEST_ZUSATZ"])
        self.assertFalse(result["struktur"]["gleich"])
        self.assertIn("BUTTONS", result["struktur"]["geaenderte_seitenfelder"]["\\FX S01 Hoch.tml"])

    def test_tpe_zuordnung_mit_gleichem_namen_aber_falschem_ziel(self):
        exported = self.export("gemeinsam.tpz2", self.data)
        event = json.loads(self.event.read_bytes())
        entry = json.loads(event["events"][0])
        entry["eventObject"]["flow"][5]["kPP"] = "\\FX S01 Hoch.tml"
        event["events"][0] = json.dumps(entry)
        changed = self.root / "falsches-ziel.tpe"
        changed.write_text(json.dumps(event), encoding="utf-8")
        result = compare(self.pages, [exported], changed, self.expected)
        self.assertEqual(result["paket"]["status"], "abweichend")
        self.assertTrue(any("Orientation 2 Seitenziel" in error for error in result["paket"]["abweichungen"]))

    def test_unbekannte_exportstruktur_und_ungueltiges_raster(self):
        malformed = self.change_page("negativ.tpz2", lambda page: page.update(KEY_ROWS=-1))
        with self.assertRaisesRegex(ValueError, "FX S01 Hoch.tml.*KEY_ROWS"):
            compare(self.pages, [malformed], self.event, self.expected)
        different = self.export("anderes-format.tpz2", self.data)
        with ZipFile(different, "a") as archive:
            archive.writestr("img/test", "synthetisch")
        with self.assertRaisesRegex(ValueError, "Dateiliste"):
            compare(self.pages, [different], self.event, self.expected)


if __name__ == "__main__":
    unittest.main(verbosity=2)
