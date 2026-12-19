"""r004 · Responsives Webraster und ein eigenständiger nativer Schalter."""
from base64 import b64encode, b64decode
from io import BytesIO
from zipfile import ZipFile
import json
import sys
from pakete import OUTPUT, HERE, standardtaste, page, package, write, compact, check
from standardtaste import appearance
from bauen import color

FILE = OUTPUT / 'FX-Drehung-Schalter-r004.tpz2'
TITLE = 'FX Drehung Schalter r004'
VALUE = dict(STATE_ID='_fx_drehung_r004_tp05', STATE_PRETTY_NAME='FX Drehung r004 TP 05',
             STATE_COLOR='#85edce', STATE_DEFAULT_VALUE='AUS', kiP=0, kT=0)
REF = '$' + '{value:' + VALUE['STATE_ID'] + '}'
COLORS = {'EIN': '007F69', 'AUS': '2766C7'}


def op(kind, **fields):
    return dict(KEY_TYPE=kind, kIEn=True, **fields)


def set_value(value):
    return op('SET_CUSTOM_STATE_ACTION', kSI=VALUE['STATE_ID'],
              kPN=VALUE['STATE_PRETTY_NAME'], kSV=value)


def when(value, *actions):
    condition = dict(vari=VALUE['STATE_ID'], varp=VALUE['STATE_PRETTY_NAME'],
                     varc=REF, cmp=0, lc=0, val=value)
    return [op('EXTENDED_IF_STATEMENT', kL=[condition]), *actions, op('LOGIC_IF_END_ACTION')]


def visual(value):
    return appearance('05', COLORS[value])


def toggle():
    # Die drei einzelnen Bedingungen verhindern ein Zurückschalten im selben Durchlauf.
    # Bei einer Unterbrechung in WECHSEL führt der nächste Druck zurück zu AUS.
    return (when('EIN', set_value('WECHSEL')) +
            when('AUS', set_value('EIN'), visual('EIN')) +
            when('WECHSEL', set_value('AUS'), visual('AUS')))


def events():
    result = [op('ON_PAGE_CHANGED_EVENT', kP='\\' + TITLE + '.tml', kISC=False)]
    for state in COLORS:
        result.extend(when(state, visual(state)))
    for state in COLORS:
        result.extend([op('ON_STATE_AWARENESS_CHANGE', KEY_STATE_CACHED_NAME='',
                          KEY_STATE_DESCRIPTION='On state changes to', kPSC=False,
                          KEY_IS_NOT_EQUAL=False, kCSC=0, KEY_STATE=state,
                          KEY_STATE_ID=VALUE['STATE_ID'], kICustom=True), visual(state)])
    return result


def layout():
    obj = page()
    obj.update(KEY_ID='fxrot04tp', KEY_TITLE=TITLE, KEY_ROWS=4, KEY_COLUMNS=3,
               MAX=True, BTN_MARGIN=2)
    grid = obj['BUTTONS']
    grid[0][1] = {}
    web = standardtaste('rot04web', '', background='0B1826')
    content = (HERE / 'raster_r004.html').read_bytes()
    web.update(kCT=6, kWvU='data:text/html;base64,' + b64encode(content).decode('ascii'),
               kWvZ=1, kWvKA=0, kWvRB=0, COLS=3, ROWS=3)
    grid[0][0] = web
    switch = standardtaste('rot04switch', '05', *toggle(), background=COLORS['AUS'])
    switch.update(E=events(), TS=30)
    read = standardtaste('rot04read', '–', background='102338')
    read.update(TC=color('85EDCE'), E=[op('AUTO_UPDATE_EVENT', kTxt=REF)])
    reset = standardtaste('rot04reset', 'Reset', set_value('AUS'), background='34527D')
    grid[3][:3] = [switch, read, reset]
    return obj


def archive(obj):
    data = dict(pages=[compact(obj)], values=[VALUE], flows=[])
    return package([('version.json', dict(version=2)), ('data.json', data)])


def inspect(raw):
    check(raw == archive(layout()))
    with ZipFile(BytesIO(raw)) as z:
        check(z.namelist() == ['version.json', 'data.json'] and z.testzip() is None)
        check(json.loads(z.read('version.json')) == {'version': 2})
        data = json.loads(z.read('data.json'))
        pages = data.pop('pages')
        check(data == {'values': [VALUE], 'flows': []} and len(pages) == 1)
    obj = json.loads(pages[0])
    grid = obj['BUTTONS']
    check(sum(bool(t) for row in grid for t in row) == 4)
    web = grid[0][0]
    check((web['kCT'], web['COLS'], web['ROWS']) == (6, 3, 3))
    prefix, data = web['kWvU'].split(',', 1)
    check(prefix == 'data:text/html;base64')
    check(b64decode(data, validate=True) == (HERE / 'raster_r004.html').read_bytes())
    return obj


def build():
    raw = archive(layout())
    inspect(raw)
    report = write(FILE, raw)
    return inspect(FILE.read_bytes()), report


if __name__ == '__main__':
    obj, report = build()
    print(obj['BUTTONS'][0][0]['kWvU'] if sys.argv[1:] == ['--test-url'] else json.dumps(report))
