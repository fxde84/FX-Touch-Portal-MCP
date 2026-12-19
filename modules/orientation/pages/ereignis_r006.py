"""Nur native Kontrollseiten für Rechenweg und Filter des Seitenereignisses."""
from io import BytesIO
from zipfile import ZipFile
import json
from pakete import OUTPUT, HERE, standardtaste, page, package, write, compact, check
from bauen import color
from zustand_r004 import op

FILE = OUTPUT / 'FX-Seitenprobe-r006.tpz2'
TITLES = {s: 'FX Seitenprobe ' + s + ' r006' for s in 'AB'}
FILTERS = ('Pfad', 'Name', 'Alle')
VALUES = {key: dict(STATE_ID='_fx_rot06_' + key.lower(),
                    STATE_PRETTY_NAME='FX Seitenprobe r006 ' + key,
                    STATE_COLOR='#85edce', STATE_DEFAULT_VALUE='0' if key == 'Zahl' else 'AUS',
                    kiP=0, kT=int(key == 'Zahl')) for key in ('Zahl', *FILTERS)}


def ref(key):
    return '$' + '{value:' + VALUES[key]['STATE_ID'] + '}'


def put(key, value):
    v = VALUES[key]
    return op('SET_CUSTOM_STATE_ACTION', kSI=v['STATE_ID'], kPN=v['STATE_PRETTY_NAME'], kSV=value)


def monitor(key, pattern, prefix):
    v = VALUES[key]
    tile = standardtaste(prefix + 'head' + key, key if key != 'Alle' else 'Alle *', background='193958')
    # Erst nach einem Tipp auf +1. Jeder Filter darf genau einmal von ? auf JA wechseln.
    condition = dict(vari=v['STATE_ID'], varp=v['STATE_PRETTY_NAME'],
                     varc=ref(key), cmp=0, lc=0, val='?')
    tile['E'] = [op('ON_PAGE_CHANGED_EVENT', kP=pattern, kISC=False),
                 op('EXTENDED_IF_STATEMENT', kL=[condition]), put(key, 'JA'),
                 op('LOGIC_IF_END_ACTION')]
    return tile


def layout(side):
    other = 'B' if side == 'A' else 'A'
    obj = page()
    obj.update(KEY_ID='fxrot06' + side.lower(), KEY_TITLE=TITLES[side],
               KEY_ROWS=3, KEY_COLUMNS=4, MAX=True, BTN_MARGIN=3)
    grid = obj['BUTTONS']
    prefix = 'rot06' + side.lower()
    plus = op('CALCULATE_STATES_ACTION', kS1=compact(VALUES['Zahl']),
              kS2=ref('Zahl'), kC=1, kV='1')
    grid[0][0] = standardtaste(prefix+'start', '+1', *(put(k, '?') for k in FILTERS),
                              plus, background='007F69')
    patterns = ['\\' + TITLES[side] + '.tml', TITLES[side], '*']
    for i, (key, pattern) in enumerate(zip(FILTERS, patterns), 1):
        grid[0][i] = monitor(key, pattern, prefix)
    for i, key in enumerate(VALUES):
        display = standardtaste(prefix + 'read' + key, '–', background='102338')
        display.update(TC=color('85EDCE'), E=[op('AUTO_UPDATE_EVENT', kTxt=ref(key))])
        grid[1][i] = display
    grid[2][0] = standardtaste(prefix+'side', side, background='193958')
    grid[2][1] = standardtaste(prefix+'stop', 'Stop',
                               *(put(k, v['STATE_DEFAULT_VALUE']) for k, v in VALUES.items()),
                               background='543246')
    go = op('GOTO_PAGE_ACTION', KEY_PAGE_NAME='\\' + TITLES[other] + '.tml')
    grid[2][2] = standardtaste(prefix+'go', 'Zu ' + other, go)
    grid[2][2]['COLS'] = 2
    return obj


def archive(pages):
    data = dict(pages=[compact(p) for p in pages], values=list(VALUES.values()), flows=[])
    return package([('version.json', dict(version=2)), ('data.json', data)])


def inspect(raw):
    check(raw == archive([layout(side) for side in 'AB']))
    with ZipFile(BytesIO(raw)) as z:
        check(z.namelist() == ['version.json', 'data.json'] and z.testzip() is None)
        check(json.loads(z.read('version.json')) == {'version': 2})
        data = json.loads(z.read('data.json'))
        pages = [json.loads(p) for p in data['pages']]
        check(len(pages) == 2 and data['flows'] == [] and data['values'] == list(VALUES.values()))
    ids = set()
    for obj in pages:
        tiles = [t for row in obj['BUTTONS'] for t in row if t]
        check(len(tiles) == 11)
        for t in tiles:
            check(t['kCT'] == 1 and not t['C'] and t['id'] not in ids)
            ids.add(t['id'])
            check(not any(cmd['KEY_TYPE'] == 'GOTO_PAGE_ACTION' for cmd in t['E']))
    return pages


def build():
    raw = archive([layout(s) for s in 'AB'])
    inspect(raw)
    report = write(FILE, raw)
    return inspect(FILE.read_bytes()), report


if __name__ == '__main__':
    print(json.dumps(build()[1]))
