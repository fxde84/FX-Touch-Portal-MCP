"""Formatlabor r001. Zwei eigenständige TPZ2, nur lokale Testbedienung."""
from base64 import b64encode, b64decode
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUTPUT = ROOT / '.build' / 'orientation'
OUTPUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / 'experiments' / 'display'))
from werkbank import package, write, compact, page, standardtaste, feedback

TITLES = {'hoch': 'FX Drehung Hoch r001', 'quer': 'FX Drehung Quer r001',
          'web': 'FX Drehung Web r001'}


def webview(key, file, cols):
    uri = 'data:text/html;base64,' + b64encode((HERE / file).read_bytes()).decode('ascii')
    tile = standardtaste('rot' + key, '', background='102338')
    tile.update(kCT=6, kWvU=uri, kWvZ=1, kWvKA=0, kWvRB=0, COLS=cols)
    return tile


def layout(key):
    obj = page()
    cols = {'hoch': 2, 'quer': 4, 'web': 1}[key]
    rows = 1 if key == 'web' else 8 // cols + 1
    obj.update(KEY_ID='fxrot01' + key, KEY_TITLE=TITLES[key], KEY_COLUMNS=cols,
               KEY_ROWS=rows, MAX=True, BTN_MARGIN=0 if key == 'web' else 3)
    grid = obj['BUTTONS']
    grid[0][1] = {}
    if key == 'web':
        grid[0][0] = webview('web', 'web.html', 1)
        return obj
    for i in range(8):
        name = f'{i+1:02}'
        grid[i // cols][i % cols] = standardtaste('rot' + key + name, name, *feedback(name))
    other = 'quer' if key == 'hoch' else 'hoch'
    action = dict(KEY_TYPE='GOTO_PAGE_ACTION', kIEn=True, KEY_PAGE_NAME='\\' + TITLES[other] + '.tml')
    grid[rows-1][0] = webview(key, 'sensor.html', cols-1)
    grid[rows-1][cols-1] = standardtaste('rot' + key + 'go', other.title(), action, background='007F69')
    return obj


def check(ok):
    if not ok:
        raise ValueError('Paket weicht vom Laborvertrag ab')


def inspect_package(raw, keys):
    with ZipFile(BytesIO(raw)) as z:
        check(z.namelist() == ['version.json', 'data.json'] and z.testzip() is None)
        check(json.loads(z.read('version.json')) == {'version': 2})
        data = json.loads(z.read('data.json'))
        pages = [json.loads(p) for p in data.pop('pages')]
        check(data == {'values': [], 'flows': []} and len(keys) == len(pages))
    ids = set()
    for key, obj in zip(keys, pages):
        check(obj == layout(key))
        rows, cols = obj['KEY_ROWS'], obj['KEY_COLUMNS']
        check((rows, cols) == {'web': (1, 1), 'hoch': (5, 2), 'quer': (3, 4)}[key])
        grid = obj['BUTTONS']
        tiles = [t for row in grid for t in row if t]
        check(len(tiles) == (1 if key == 'web' else 10))
        for t in tiles:
            check(t['id'] not in ids and not t['E'] and not t['C'])
            ids.add(t['id'])
        web = grid[rows-1][0]
        check(web['kCT'] == 6 and not web['A'] and web['COLS'] == max(1, cols-1))
        prefix, body = web['kWvU'].split(',', 1)
        source = 'web.html' if key == 'web' else 'sensor.html'
        check(prefix == 'data:text/html;base64' and b64decode(body, validate=True) == (HERE / source).read_bytes())
        if key != 'web':
            check([t['T'] for t in tiles[:8]] == [f'{n:02}' for n in range(1, 9)])
            check(tiles[-1]['A'][0]['KEY_PAGE_NAME'] == '\\' + pages[1-keys.index(key)]['KEY_TITLE'] + '.tml')
    return pages


def build():
    report = {}
    for kind, keys in [('Nativ', ['hoch', 'quer']), ('Web', ['web'])]:
        data = dict(pages=[compact(layout(k)) for k in keys], values=[], flows=[])
        raw = package([('version.json', dict(version=2)), ('data.json', data)])
        inspect_package(raw, keys)
        path = OUTPUT / f'FX-Drehung-{kind}-r001.tpz2'
        report[kind] = write(path, raw)
        inspect_package(path.read_bytes(), keys)
    return report


if __name__ == '__main__':
    print(json.dumps(build()))
