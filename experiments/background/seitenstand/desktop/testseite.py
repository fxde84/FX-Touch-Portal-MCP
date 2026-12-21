"""Eigene, synthetische W03-Seite. Paketbau im Projekt, kein Import."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EXPERIMENTS = HERE.parents[2]
sys.path.insert(0, str(EXPERIMENTS / 'display'))

TITLE = 'FX W03 Seitenprobe'
PAGE_ID = 'fxw03seitenprobe'
TARGET = dict(KEY_TYPE='GOTO_PAGE_ACTION', kIEn=True, KEY_PAGE_NAME='\\(main).tml')
PACKAGE = EXPERIMENTS.parent / '.build' / 'w03' / 'FX-W03-Seitenprobe.tpz2'


def layout():
    from werkbank import page, standardtaste
    obj = page()
    obj.update(KEY_ID=PAGE_ID, KEY_TITLE=TITLE, KEY_ROWS=2, KEY_COLUMNS=4)
    grid = [[{} for _ in range(15)] for _ in range(15)]
    grid[0][0] = standardtaste('w03title', 'W03 Seitenprobe', background='193958')
    grid[1][0] = standardtaste('w03main', 'Zurück zu Main', TARGET.copy(), background='24556D')
    grid[1][0]['COLS'] = 2
    obj['BUTTONS'] = grid
    return obj


def build():
    from werkbank import archive, write
    from paket import build as build_hg
    return {'page': write(PACKAGE, archive(layout())), 'pairingProfile': build_hg()}


if __name__ == '__main__':
    print(json.dumps(build()))
