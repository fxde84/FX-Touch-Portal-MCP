"""Archiv und Modell. Die Zustellung an eine aktive Seite bleibt ein Gerätetest."""
import _pages
import json
from zipfile import ZipFile
from automatik_r007 import FILE, archive, check, write
from nativ_r005 import layout

report = write(FILE, archive())
with ZipFile(FILE) as z:
    check(z.testzip() is None and z.namelist() == ['version.json', 'data.json'])
    check(json.loads(z.read('version.json')) == {'version': 2})
    data = json.loads(z.read('data.json'))
    pages = [json.loads(p) for p in data['pages']]
check(len(pages) == 2 and data['flows'] == [])
keys = [f'_fx_drehung_r007_{i:02}' for i in range(1, 9)]
mode = '_fx_drehung_r007_modus'
source = '_fx_rot06_alle'
check([v['STATE_ID'] for v in data['values']] == keys + [mode])
check([v['STATE_DEFAULT_VALUE'] for v in data['values']] == ['AUS']*8 + ['Start'])
ids = set()
routes = {}
for page, side, cols, signal, target in zip(pages, ['Quer','Hoch'], [4,2], ['1','2'], ['Hoch','Quer']):
    check(page['KEY_TITLE'] == f'FX Drehung {side} r007')
    check(page['KEY_COLUMNS'] == cols and page['KEY_ROWS'] == 12 // cols)
    grid = page['BUTTONS']
    tiles = [grid[j // cols][j % cols] for j in range(12)]
    check(len([t for row in grid for t in row if t]) == 12)
    original = layout(side)['BUTTONS']
    for j in range(8):
        old = original[j // cols][j % cols]
        check(tiles[j] == json.loads(json.dumps(old).replace('rot05','rot07').replace('r005','r007')))
    for tile in tiles:
        check(tile['id'] not in ids and tile['kCT'] == 1 and not tile['C'])
        ids.add(tile['id'])
        for action in tile['E'] + tile['A']:
            check(action['kIEn'] is True)
            if action['KEY_TYPE'] == 'SET_CUSTOM_STATE_ACTION':
                check(action['kSI'] in keys + [mode])
            if action['KEY_TYPE'] == 'GOTO_PAGE_ACTION':
                check(tile is tiles[8] and action in tile['E'])
    marker, shown, start, stop = tiles[8:]
    check(marker['T'] == side.upper() and not marker['A'] and not shown['A'])
    check(shown['E'][0]['kTxt'] == '${value:_fx_rot06_alle}')
    check(start['E'][0]['kTxt'] == '${value:_fx_drehung_r007_modus}')
    for btn, text in [(start,'AUTO'), (stop,'Start')]:
        cmd, = btn['A']
        check(cmd['KEY_TYPE'] == 'SET_CUSTOM_STATE_ACTION' and cmd['kSI'] == mode and cmd['kSV'] == text)
    check([a['KEY_TYPE'] for a in marker['E']] == ['ON_STATE_AWARENESS_CHANGE',
          'EXTENDED_IF_STATEMENT', 'GOTO_PAGE_ACTION', 'LOGIC_IF_END_ACTION'])
    event, guard, go, end = marker['E']
    condition, = guard['kL']
    check(event['KEY_STATE_ID'] == source and event['KEY_STATE'] == signal)
    check(event['kICustom'] and not event['KEY_IS_NOT_EQUAL'] and event['kCSC'] == 0)
    check(condition['vari'] == mode and condition['val'] == 'AUTO' and condition['cmp'] == 0)
    check(go['KEY_PAGE_NAME'] == f'\\FX Drehung {target} r007.tml')
    routes[side] = (event['KEY_STATE'], condition['val'], target)


def step(side, reading, status):
    expected, required, target = routes[side]
    return target if reading == expected and status == required else side


cases = 0
for side in routes:
    for status in ('Start','AUTO',''):
        for reading in ('1','2','0','3','?','AUS','JA',''):
            expected = {'1':'Hoch','2':'Quer'}.get(reading, side) if status == 'AUTO' else side
            check(step(side, reading, status) == expected)
            check(step(expected, reading, status) == expected)
            cases += 1
print(json.dumps(dict(**report, cases=cases, pages=len(pages), buttons=len(ids))))
