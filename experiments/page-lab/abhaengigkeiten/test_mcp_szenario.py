from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile
import json

from beispiele import OUTPUT
from mcp_szenario import run
from pruefen import inspect

SOLL = Path(__file__).with_name("soll.json")


class McpSzenarien(unittest.TestCase):
    def setUp(self):
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    def test_regulaere_szenarien(self):
        for scenario, filename, expected, status in (
            ("matching", "passend.tpe", SOLL, "passend"),
            ("missing", None, SOLL, "fehlend"),
            ("foreign", "fremd.tpe", SOLL, "fremd"),
            ("unknown", None, None, "unbekannt"),
        ):
            with self.subTest(scenario=scenario), TemporaryDirectory(dir=OUTPUT.parent) as tmp:
                root = Path(tmp)
                result = run(scenario, root)
                event = root / filename if filename else None
                report = inspect(root / "seiten.tpz2", event, expected)
                self.assertEqual(result, dict(valid=True, scenario=scenario, report=report))
                self.assertEqual(report["status"], status)
                self.assertEqual(len(report["seiten"]), 2)
                self.assertEqual(len(report["werte"]), 9)

    def test_ungueltiges_raster(self):
        with TemporaryDirectory(dir=OUTPUT.parent) as tmp:
            root = Path(tmp)
            self.assertEqual(run("invalid-raster", root), dict(valid=False, error="invalid-package"))
            bad = root / "ungueltiges-raster.tpz2"
            with ZipFile(bad) as archive:
                data = json.loads(archive.read("data.json"))
                self.assertEqual(json.loads(data["pages"][0])["KEY_ROWS"], -1)
            with self.assertRaisesRegex(ValueError, "FX S01 Hoch.tml: KEY_ROWS"):
                inspect(bad, root / "passend.tpe", SOLL)
            self.assertEqual(inspect(root / "seiten.tpz2", root / "passend.tpe", SOLL)["status"], "passend")

    def test_fremdes_szenario_erzeugt_keine_dateien(self):
        with TemporaryDirectory(dir=OUTPUT.parent) as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                run("../seiten.tpz2", root)
            self.assertEqual(list(root.iterdir()), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
