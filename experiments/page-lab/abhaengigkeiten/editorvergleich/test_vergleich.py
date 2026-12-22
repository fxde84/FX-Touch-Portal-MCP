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
from vergleich import analyze_value_dependencies, compare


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

    def value_usage_data(self):
        data = deepcopy(self.data)
        reference = json.loads(data["pages"][0])
        readout = reference["BUTTONS"][0][0]
        action = reference["BUTTONS"][4][1]["A"][0]
        main = reference["BUTTONS"][5][1]

        def button(key, read, write):
            tile = deepcopy(readout)
            tile.update(id="probe-" + key, T=key, E=[], A=[])
            if read:
                tile["E"].append(dict(readout["E"][0], kTxt="${value:" + key + "}"))
            if write:
                tile["A"].append(dict(action, kSI=key, kPN=key, kSV="TEST"))
            return tile

        data["pages"] = []
        for index, (title, first, second) in enumerate((
                ("Wertprobe A", button("text", True, False), button("aktion", False, True)),
                ("Wertprobe B", button("beide", True, True), button("Kontrolle", False, False))), 1):
            page = deepcopy(reference)
            grid = [[{} for _ in range(15)] for _ in range(15)]
            grid[0][:2] = [first, second]
            grid[1][1] = dict(deepcopy(main), id=f"probe-main-{index}")
            page.update(KEY_ID=f"probe-page-{index}", KEY_TITLE=title,
                        KEY_ROWS=2, KEY_COLUMNS=2, BUTTONS=grid)
            data["pages"].append(json.dumps(page))
        data["values"] = [dict(deepcopy(value), STATE_ID=key, STATE_PRETTY_NAME=key)
                          for key, value in zip(("text", "aktion", "beide", "unbenutzt"), data["values"])]
        return data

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

        analysis = subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", "-c",
             "from pathlib import Path; import runpy, json; "
             "analyze = runpy.run_path('pruefer/editorvergleich/vergleich.py')['analyze_value_dependencies']; "
             "print(json.dumps(analyze([Path('export.tpz2')])))"],
            cwd=guest, capture_output=True, encoding="utf-8", timeout=10,
        )
        self.assertEqual(analysis.returncode, 0, analysis.stderr)
        self.assertEqual(json.loads(analysis.stdout), analyze_value_dependencies([exported]))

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

        dependencies = analyze_value_dependencies([exported], [value["STATE_ID"] for value in self.data["values"]])
        self.assertEqual(dependencies["fehlende_benutzte_definitionen"],
                         [f"_fx_s01_{n:02}" for n in range(1, 9)])
        self.assertEqual(sum(row["readout"] for row in dependencies["werte"].values()), 16)
        self.assertEqual(dependencies["werte"]["_fx_s01_modus"]["aktion"], 4)
        self.assertEqual(dependencies["fehlende_unbenutzte_solldefinitionen"], [])
        self.assertEqual(dependencies["sollvollstaendigkeit"], "unvollständig")

    def test_wertverwendung_vier_faelle(self):
        data = self.value_usage_data()
        expected = [value["STATE_ID"] for value in data["values"]]
        source = self.export("wertverwendung.tpz2", data)
        result = analyze_value_dependencies([source], expected)
        self.assertEqual(result["sollvollstaendigkeit"], "vollständig")
        self.assertEqual(result["fehlende_benutzte_definitionen"], [])
        self.assertEqual(result["fehlende_unbenutzte_solldefinitionen"], [])
        expected_usage = {
            "text": ("readout", [{"seite": "\\Wertprobe A.tml", "taste": "text"}], []),
            "aktion": ("aktion", [], [{"seite": "\\Wertprobe A.tml", "taste": "aktion"}]),
            "beide": ("beide", [{"seite": "\\Wertprobe B.tml", "taste": "beide"}],
                      [{"seite": "\\Wertprobe B.tml", "taste": "beide"}]),
            "unbenutzt": ("unbenutzt", [], []),
        }
        for key, (usage, reads, writes) in expected_usage.items():
            with self.subTest(wert=key):
                self.assertEqual(result["werte"][key], dict(verwendung=usage, definition=True,
                    readout=len(reads), aktion=len(writes), readout_referenzen=reads, aktions_referenzen=writes))

    def test_wertverwendung_exportverlust_und_liefersoll(self):
        data = self.value_usage_data()
        data["values"] = [value for value in data["values"] if value["STATE_ID"] in {"aktion", "beide"}]
        exported = self.export("wertverlust.tpz2", data)
        for expected, missing_unused, status in (
                (["text", "aktion", "beide", "unbenutzt"], ["unbenutzt"], "unvollständig"),
                (["text", "aktion", "beide"], [], "unvollständig"),
                (None, [], "ungeprüft"),
                ([], [], "vollständig")):
            with self.subTest(soll=expected):
                result = analyze_value_dependencies([exported], expected)
                self.assertEqual(result["fehlende_benutzte_definitionen"], ["text"])
                self.assertEqual(result["fehlende_unbenutzte_solldefinitionen"], missing_unused)
                self.assertEqual(result["sollvollstaendigkeit"], status)
                self.assertFalse(result["werte"]["text"]["definition"])
                self.assertEqual(result["werte"]["text"]["verwendung"], "readout")
                self.assertTrue(result["werte"]["aktion"]["definition"])
                self.assertTrue(result["werte"]["beide"]["definition"])
                if missing_unused:
                    self.assertFalse(result["werte"]["unbenutzt"]["definition"])
                    self.assertEqual(result["werte"]["unbenutzt"]["verwendung"], "unbenutzt")
                else:
                    self.assertNotIn("unbenutzt", result["werte"])

    def test_wertverwendung_fehlende_aktionsdefinitionen(self):
        data = self.value_usage_data()
        data["values"] = [value for value in data["values"] if value["STATE_ID"] in {"text", "unbenutzt"}]
        result = analyze_value_dependencies([self.export("fehlende-aktionen.tpz2", data)])
        self.assertEqual(result["fehlende_benutzte_definitionen"], ["aktion", "beide"])
        self.assertEqual(result["werte"]["aktion"]["aktion"], 1)
        self.assertEqual(result["werte"]["beide"]["readout"], 1)
        self.assertEqual(result["werte"]["beide"]["aktion"], 1)
        self.assertEqual(result["fehlende_unbenutzte_solldefinitionen"], [])

    def test_wertverwendung_gemeinsame_lieferung(self):
        data = self.value_usage_data()
        complete = self.export("vollstaendig.tpz2", data)
        left = self.export("links.tpz2", dict(data, pages=data["pages"][:1], values=[]))
        right = self.export("rechts.tpz2", dict(data, pages=data["pages"][1:]))
        self.assertEqual(analyze_value_dependencies([left])["fehlende_benutzte_definitionen"], ["aktion", "text"])
        self.assertEqual(analyze_value_dependencies([left, right]), analyze_value_dependencies([complete]))

    def test_wertverwendung_nur_sichtbare_einfache_aktive_bezuege(self):
        data = self.value_usage_data()
        source = self.export("wertverwendung-unveraendert.tpz2", data)
        page = json.loads(data["pages"][0])
        tile = page["BUTTONS"][0][0]
        event = tile["E"][0]
        action = page["BUTTONS"][0][1]["A"][0]
        tile["E"].extend([
            dict(event, kIEn=False, kTxt="${value:inaktiv}"),
            dict(event, kIEn=1, kTxt="${value:numerisch}"),
            dict(event, KEY_TYPE="ANDERES_EVENT", kTxt="${value:anderes}"),
            dict(event, kTxt="$local{state01}"),
            dict(event, kTxt="Text ${value:zusammengesetzt}"),
            dict(event, kTxt="${value:text} ${value:beide}"),
        ])
        tile["A"].extend([
            dict(action, kIEn=False, kSI="inaktiv"),
            dict(action, kIEn=1, kSI="numerisch"),
            dict(action, KEY_TYPE="ANDERE_ACTION", kSI="anderes"),
            dict(action, kSI="$local{state01}"),
            dict(action, kSI="${value:ausdruck}"),
            dict(action, kSI="text ${value:beide}"),
            dict(action, kSI=123),
            dict(action, kSI=""),
        ])
        page["BUTTONS"][14][14] = dict(T="versteckt", E=[dict(event, kTxt="${value:versteckt}")],
                                        A=[dict(action, kSI="versteckt")])
        data["pages"][0] = json.dumps(page)
        exported = self.export("wertverwendung-eingeschraenkt.tpz2", data)
        self.assertEqual(analyze_value_dependencies([exported]), analyze_value_dependencies([source]))

    def test_wertverwendung_validiert_exporte_und_soll(self):
        data = self.value_usage_data()
        source = self.export("wertverwendung-validierung.tpz2", data)
        with self.assertRaisesRegex(ValueError, "Ein oder zwei"):
            analyze_value_dependencies([])
        with self.assertRaisesRegex(ValueError, "Derselbe Export"):
            analyze_value_dependencies([source, source])
        duplicate = self.export("zweite-gleiche-seiten.tpz2", data)
        with self.assertRaisesRegex(ValueError, "Seitenziel in mehreren Exporten"):
            analyze_value_dependencies([source, duplicate])
        left = self.export("linke-wertseite.tpz2", dict(data, pages=data["pages"][:1]))
        changed = deepcopy(data)
        changed["values"][0]["STATE_DEFAULT_VALUE"] = "ANDERS"
        right = self.export("rechte-wertseite.tpz2", dict(changed, pages=data["pages"][1:]))
        with self.assertRaisesRegex(ValueError, "Wertdefinition zwischen Exporten abweichend"):
            analyze_value_dependencies([left, right])
        with self.assertRaisesRegex(ValueError, "Liefersoll"):
            analyze_value_dependencies([source], "text")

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
