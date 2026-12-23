"""Aufrufprüfungen der lokalen Wertliefer-CLI mit ausschließlich TPZ2/JSON."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from vergleich import MAIN


CLI = Path(__file__).with_name("wertlieferung.py").resolve()


def button(key, read=False, write=False):
    tile = {"T": key, "E": [], "A": []}
    if read:
        tile["E"].append(dict(KEY_TYPE="AUTO_UPDATE_EVENT", kIEn=True, kTxt="${value:" + key + "}"))
    if write:
        tile["A"].append(dict(KEY_TYPE="SET_CUSTOM_STATE_ACTION", kIEn=True, kSI=key, kSV="TEST"))
    return tile


def page(title, buttons, columns=2):
    tiles = buttons + [{"T": "Zurück zu Main", "A": [MAIN], "E": []}]
    grid = [[{} for _ in range(15)] for _ in range(15)]
    for index, tile in enumerate(tiles):
        grid[index // columns][index % columns] = tile
    rows = (len(tiles) + columns - 1) // columns
    return dict(KEY_TITLE=title, KEY_ROWS=rows, KEY_COLUMNS=columns, BUTTONS=grid)


def definitions(ids):
    return [dict(STATE_ID=key, STATE_PRETTY_NAME=key, STATE_DEFAULT_VALUE="AUS",
                 STATE_COLOR="#85edce", kiP=0, kT=0) for key in ids]


class WertlieferungTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.ids = ["text", "aktion", "beide", "unbenutzt"]
        self.pages = [page("Wertprobe A", [button("text", read=True), button("aktion", write=True)]),
                      page("Wertprobe B", [button("beide", read=True, write=True)])]
        self.full = self.pack("vollstaendig.tpz2", self.pages, definitions(self.ids))
        self.loss = self.pack("verlust.tpz2", self.pages, definitions(["aktion", "beide"]))

    def pack(self, name, pages, values):
        path = self.root / name
        data = dict(pages=[json.dumps(p) for p in pages], values=values, flows=[])
        with ZipFile(path, "x") as archive:
            archive.writestr("version.json", json.dumps({"version": 2}))
            archive.writestr("data.json", json.dumps(data))
        return path

    def run_cli(self, files, expected=None, code=0):
        args = [sys.executable, "-X", "utf8", "-B", str(CLI), *map(str, files)]
        if expected is not None:
            args.extend(["--soll", str(expected)])
        result = subprocess.run(args, cwd=self.root, capture_output=True, encoding="utf-8",
                                timeout=10, check=False)
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        if code == 2:
            self.assertEqual(result.stdout, "")
            self.assertTrue(result.stderr)
            return None
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    def soll(self, value):
        path = self.root / "soll.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def test_s01_readout_verlust(self):
        readouts = [f"_fx_s01_{n:02}" for n in range(1, 9)]
        modus = "_fx_s01_modus"
        buttons = [button(key, read=True) for key in readouts] + [button(modus, write=True)] * 2
        pages = [page("FX S01 Hoch", buttons), page("FX S01 Quer", buttons, columns=4)]
        complete = self.pack("s01-vollstaendig.tpz2", pages, definitions(readouts + [modus]))
        self.assertEqual(self.run_cli([complete], self.soll(readouts + [modus]))["sollvollstaendigkeit"],
                         "vollständig")
        exported = self.pack("s01-verlust.tpz2", pages, definitions([modus]))
        report = self.run_cli([exported], self.soll(readouts + [modus]), 1)
        self.assertEqual(report["fehlende_benutzte_definitionen"], readouts)
        self.assertEqual(report["fehlende_unbenutzte_solldefinitionen"], [])
        self.assertEqual(report["sollvollstaendigkeit"], "unvollständig")
        self.assertEqual(sum(row["readout"] for row in report["werte"].values()), 16)
        self.assertEqual(report["werte"][modus]["aktion"], 4)

    def test_vierfall_und_sollvarianten(self):
        report = self.run_cli([self.full], self.soll(self.ids))
        expected_usage = {"text": "readout", "aktion": "aktion", "beide": "beide", "unbenutzt": "unbenutzt"}
        self.assertEqual({key: row["verwendung"] for key, row in report["werte"].items()}, expected_usage)
        self.assertEqual(report["sollvollstaendigkeit"], "vollständig")
        for expected, missing_unused, status in (
                (self.ids, ["unbenutzt"], "unvollständig"),
                (self.ids[:3], [], "unvollständig"),
                (None, [], "ungeprüft"),
                ([], [], "vollständig")):
            with self.subTest(expected=expected):
                report = self.run_cli([self.loss], self.soll(expected) if expected is not None else None, 1)
                self.assertEqual(report["fehlende_benutzte_definitionen"], ["text"])
                self.assertEqual(report["fehlende_unbenutzte_solldefinitionen"], missing_unused)
                self.assertEqual(report["sollvollstaendigkeit"], status)
                self.assertEqual(report["werte"]["text"]["readout_referenzen"],
                                 [{"seite": "\\Wertprobe A.tml", "taste": "text"}])
        self.assertEqual(self.run_cli([self.full], code=1)["sollvollstaendigkeit"], "ungeprüft")
        self.assertEqual(self.run_cli([self.full], self.soll([]))["sollvollstaendigkeit"], "vollständig")

    def test_aktionsdefinitionen_und_gemeinsame_lieferung(self):
        missing = self.pack("aktion-fehlt.tpz2", self.pages, definitions(["text", "unbenutzt"]))
        report = self.run_cli([missing], self.soll(self.ids), 1)
        self.assertEqual(report["fehlende_benutzte_definitionen"], ["aktion", "beide"])
        left = self.pack("links.tpz2", self.pages[:1], [])
        right = self.pack("rechts.tpz2", self.pages[1:], definitions(self.ids))
        self.assertEqual(self.run_cli([left, right], self.soll(self.ids)),
                         self.run_cli([self.full], self.soll(self.ids)))

    def test_fehlerhafte_eingaben(self):
        self.run_cli([], code=2)
        self.run_cli([self.full, self.full], code=2)
        self.run_cli([self.full, self.loss, self.full], code=2)
        self.run_cli([self.full, self.loss], code=2)
        self.run_cli([self.root / "fehlt.tpz2"], code=2)
        invalid = deepcopy(self.pages[0])
        invalid["KEY_ROWS"] = 0
        self.run_cli([self.pack("raster.tpz2", [invalid], [])], code=2)
        left = self.pack("konflikt-a.tpz2", self.pages[:1], definitions(["text"]))
        value = definitions(["text"])[0]
        value["STATE_DEFAULT_VALUE"] = "ANDERS"
        right = self.pack("konflikt-b.tpz2", self.pages[1:], [value])
        self.run_cli([left, right], code=2)
        broken = self.root / "defekt.tpz2"
        broken.write_bytes(b"not a zip")
        self.run_cli([broken], code=2)
        for expected in (None, {}, "text", [7], [""]):
            with self.subTest(expected=expected):
                self.run_cli([self.full], self.soll(expected), 2)
        malformed = self.soll([])
        malformed.write_text("[", encoding="utf-8")
        self.run_cli([self.full], malformed, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
