"""Zwei native Seiten mit gemeinsamen Werten und passiver Seitenereignisprobe."""
from io import BytesIO
from zipfile import ZipFile
import json
from pakete import OUTPUT, HERE, standardtaste, page, package, write, compact, check
from standardtaste import appearance
from bauen import color
from zustand_r004 import op, COLORS

FILE = OUTPUT / 'FX-Drehung-Nativ-r005.tpz2'
PAGES = {'Quer': 4, 'Hoch': 2}
NAMES = {key: 'FX Drehung ' + key + ' r005' for key in PAGES}
KEYS = [f'{i:02}' for i in range(1, 9)]


def value(key):
    count = key == 'Aufrufe'
    return dict(STATE_ID='_fx_drehung_r005_' + key.lower(),
                STATE_PRETTY_NAME='FX Drehung r005 ' + key,
                STATE_COLOR='#85edce', STATE_DEFAULT_VALUE='0' if count else 'AUS',
                kiP=0, kT=1 if count else 0)


VALUES = {key: value(key) for key in KEYS + ['Aufrufe']}


def ref(key):
    return '$' + '{value:' + VALUES[key]['STATE_ID'] + '}'


def path(key):
    return '\\' + NAMES[key] + '.tml'


def set_value(key, state):
    v = VALUES[key]
    return op('SET_CUSTOM_STATE_ACTION', kSI=v['STATE_ID'], kPN=v['STATE_PRETTY_NAME'], kSV=state)


def when(key, state, *actions):
    v = VALUES[key]
    test = dict(vari=v['STATE_ID'], varp=v['STATE_PRETTY_NAME'], varc=ref(key),
                cmp=0, lc=0, val=state)
    return [op('EXTENDED_IF_STATEMENT', kL=[test]), *actions, op('LOGIC_IF_END_ACTION')]


def switch(side, key, prefix):
    def visual(state):
        return appearance(key, COLORS[state])

    actions = (when(key, 'EIN', set_value(key, 'WECHSEL')) +
               when(key, 'AUS', set_value(key, 'EIN'), visual('EIN')) +
               when(key, 'WECHSEL', set_value(key, 'AUS'), visual('AUS')))
    tile = standardtaste(prefix + key, key, *actions, background=COLORS['AUS'])
    events = [op('ON_PAGE_CHANGED_EVENT', kP=path(side), kISC=False)]
    for state in COLORS:
        events.extend(when(key, state, visual(state)))
    for state in COLORS:
        events.extend([op('ON_STATE_AWARENESS_CHANGE', KEY_STATE_CACHED_NAME='',
                          KEY_STATE_DESCRIPTION='On state changes to', kPSC=False,
                          KEY_IS_NOT_EQUAL=False, kCSC=0, KEY_STATE=state,
                          KEY_STATE_ID=VALUES[key]['STATE_ID'], kICustom=True), visual(state)])
    tile.update(E=events, TS=26)
    return tile


def layout(side):
    other = 'Hoch' if side == 'Quer' else 'Quer'
    cols = PAGES[side]
    prefix = 'rot05' + side[0].lower()
    obj = page()
    obj.update(KEY_ID='fxrot05' + side.lower(), KEY_TITLE=NAMES[side], KEY_ROWS=12 // cols,
               KEY_COLUMNS=cols, MAX=True, BTN_MARGIN=3)
    tiles = [switch(side, key, prefix) for key in KEYS]
    marker = standardtaste(prefix + 'side', side.upper(), background='102338')
    # Genau ein Zähler pro Seitenaufruf. Kein Sprung in Ereignislisten.
    marker.update(E=[op('ON_PAGE_CHANGED_EVENT', kP=path(side), kISC=False),
                     op('CALCULATE_STATES_ACTION', kS1=compact(VALUES['Aufrufe']),
                        kS2=ref('Aufrufe'), kC=1, kV='1')])
    count = standardtaste(prefix + 'count', '–', background='102338')
    count.update(TC=color('85EDCE'), E=[op('AUTO_UPDATE_EVENT', kTxt=ref('Aufrufe'))])
    reset = standardtaste(prefix + 'reset', 'Reset', *(set_value(k, 'AUS') for k in KEYS),
                          background='543246')
    go = standardtaste(prefix + 'go', 'FX5 ' + other,
                       op('GOTO_PAGE_ACTION', KEY_PAGE_NAME=path(other)), background='1D5673')
    go['TS'] = 18
    tiles.extend([marker, count, reset, go])
    for i, tile in enumerate(tiles):
        obj['BUTTONS'][i // cols][i % cols] = tile
    return obj


def archive(pages):
    data = dict(pages=[compact(p) for p in pages], values=list(VALUES.values()), flows=[])
    return package([('version.json', dict(version=2)), ('data.json', data)])


def inspect(raw):
    check(raw == archive([layout(side) for side in PAGES]))
    with ZipFile(BytesIO(raw)) as z:
        check(z.namelist() == ['version.json', 'data.json'] and z.testzip() is None)
        check(json.loads(z.read('version.json')) == {'version': 2})
        data = json.loads(z.read('data.json'))
        pages = [json.loads(p) for p in data['pages']]
        check(len(pages) == 2 and data['flows'] == [] and data['values'] == list(VALUES.values()))
    ids = set()
    for side, obj in zip(PAGES, pages):
        tiles = [t for row in obj['BUTTONS'] for t in row if t]
        check(len(tiles) == 12 and [t['T'] for t in tiles[:8]] == KEYS)
        for t in tiles:
            check(t['id'] not in ids and t['kCT'] == 1 and not t['C'])
            ids.add(t['id'])
            check(not any(e['KEY_TYPE'] == 'GOTO_PAGE_ACTION' for e in t['E']))
        routes = [a['KEY_PAGE_NAME'] for t in tiles for a in t['A'] if a['KEY_TYPE']=='GOTO_PAGE_ACTION']
        check(routes == [path(k) for k in PAGES if k != side])
    return pages


def build():
    raw = archive([layout(side) for side in PAGES])
    inspect(raw)
    report = write(FILE, raw)
    return inspect(FILE.read_bytes()), report


if __name__ == '__main__':
    print(json.dumps(build()[1]))
