"""Archivprüfung und Modell der Aktionsfolgen. Kein Zugriff auf laufende Geräte."""
import _pages
from io import BytesIO
import json
from zipfile import ZipFile
from pakete import check
from tasten_r009 import FILE, archive, VALUES, ORIGIN

raw = FILE.read_bytes()
check(raw == archive())
with ZipFile(BytesIO(raw)) as z:
    check(z.namelist() == ['version.json', 'data.json'] and z.testzip() is None)
    check(json.loads(z.read('version.json')) == {'version': 2})
    data = json.loads(z.read('data.json'))
check(len(data['pages']) == 1 and data['flows'] == [] and len(data['values']) == 6)
page = json.loads(data['pages'][0])
grid = page['BUTTONS']
tiles = [t for row in grid for t in row if t]
check(len(tiles) == len({t['id'] for t in tiles}) == 9)
check(all(t['kCT'] == 1 and not t['C'] for t in tiles))
check((page['KEY_ROWS'], page['KEY_COLUMNS']) == (4, 3))
main = grid[3][1]
check(main['T'] == 'Zurück zu Main' and main['COLS'] == 2 and
      main['A'] == [dict(KEY_TYPE='GOTO_PAGE_ACTION', kIEn=True, KEY_PAGE_NAME='\\(main).tml')])
initial = {v['STATE_ID']: v['STATE_DEFAULT_VALUE'] for v in data['values']}
check(len(initial) == 6 and all(k.startswith('_fx_drehung_r009_') for k in initial))
for t in tiles:
    for event in t['E']:
        check(event['KEY_TYPE'] == 'AUTO_UPDATE_EVENT' and event['kTxt'] in
              {'$'+'{value:'+k+'}' for k in initial})
    for a in t['A']:
        check(a['kIEn'] and (a['KEY_TYPE'] != 'GOTO_PAGE_ACTION' or t is main))
        if a['KEY_TYPE'] == 'SET_CUSTOM_STATE_ACTION':
            check(a['kSI'] in initial)
print('Archiv OK')


def run(tile, device, state, native, shared):
    # Annahme des Modells: Touch Portal löst die lokale ID auch in Vergleichen auf.
    scope = '*' if shared else device
    active = [True]
    visual = None
    for a in tile['A']:
        kind = a['KEY_TYPE']
        if kind == 'LOGIC_IF_ACTION':
            check(a['KEY_STATE_NAME'] == 'self' and not a['KEY_STATE_TRUEFALSE'])
            active.append(not native.get(scope, False))
        elif kind == 'EXTENDED_IF_STATEMENT':
            c, = a['kL']
            check(c['cmp'] == 0)
            active.append(state[c['vari']] == c['val'].replace(ORIGIN, device))
        elif kind == 'LOGIC_ELSE_ACTION':
            active[-1] = not active[-1]
        elif kind == 'LOGIC_IF_END_ACTION':
            active.pop()
        elif all(active):
            if kind == 'SET_CUSTOM_STATE_ACTION':
                state[a['kSI']] = a['kSV'].replace(ORIGIN, device)
            elif kind == 'LOGIC_SET_BUTTON_STATE_ACTION':
                native[scope] = a['KEY_STATE_TRUEFALSE']
            elif kind == 'CHANGE_BUTTON_VISUALS_ACTION':
                visual = a['KEY_TITLE']
            else:
                raise ValueError(kind)
    check(active == [True])
    return visual


def simulate(shared):
    state, native = initial.copy(), {}
    def get(key):
        return state[VALUES[key]['STATE_ID']]
    left, test, right = grid[0][:3]
    run(left, 'x', state, native, shared)
    run(right, 'y', state, native, shared)
    for i, device in enumerate('xyxy'):
        visual = run(test, device, state, native, shared)
        expected = 'EIN' if (i % 2 == 0 if shared else i < 2) else 'AUS'
        check(visual == '05 ' + expected and get('Taste') == 'Taste ' + expected)
        check(get('Quelle') == '05 · ' + device)
        check(get('A') == ('A EIN' if i in (0, 1) else 'A AUS'))
        check(get('B') == ('B EIN' if i in (1, 2) else 'B AUS'))
    run(test, 'z', state, native, shared)
    check((get('A'), get('B')) == ('A AUS', 'B AUS'))
    run(right, 'x', state, native, shared)
    run(test, 'x', state, native, shared)
    check((get('A'), get('B')) == ('A EIN', 'B EIN'))
    run(grid[3][0], 'y', state, native, shared)
    check(state == initial)


simulate(True)
simulate(False)
print('Simulation OK · gemeinsamer und lokaler Buttonstatus, Fremdgerät, gleiche ID, Leeren')
