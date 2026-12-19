"""Prüft die Importdatei und getrennt davon das Sollverhalten des Editor-Ereignisses."""
import _pages
from io import BytesIO
import json
from zipfile import ZipFile
from instanz_r008 import FILE, archive, check, write

raw = archive()
with ZipFile(BytesIO(raw)) as z:
    check(z.testzip() is None and z.namelist() == ['version.json', 'data.json'])
    check(json.loads(z.read('version.json')) == {'version': 2})
    data = json.loads(z.read('data.json'))
    pages = [json.loads(p) for p in data['pages']]
check(len(pages) == 2 and data['flows'] == [])
keys = [f'_fx_drehung_r008_{i:02}' for i in range(1, 9)]
mode = '_fx_drehung_r008_modus'
check([v['STATE_ID'] for v in data['values']] == keys + [mode])
check([v['STATE_DEFAULT_VALUE'] for v in data['values']] == ['AUS']*8 + ['Start'])
ids = set()
for page, side, cols in zip(pages, ('Quer','Hoch'), (4,2)):
    check(page['KEY_TITLE'] == f'FX Drehung {side} r008')
    check(page['KEY_COLUMNS'] == cols and page['KEY_ROWS'] == 12 // cols)
    tiles = [t for row in page['BUTTONS'] for t in row if t]
    check([t['T'] for t in tiles] == [f'{i:02}' for i in range(1,9)] + [side.upper(),'r008','Start','Stop'])
    for i, t in enumerate(tiles):
        check(t['id'] not in ids and t['kCT'] == 1 and not t['C'])
        ids.add(t['id'])
        for action in t['A'] + t['E']:
            check(action['kIEn'] and action['KEY_TYPE'] in {
                'ON_PAGE_CHANGED_EVENT', 'ON_STATE_AWARENESS_CHANGE', 'EXTENDED_IF_STATEMENT',
                'LOGIC_IF_END_ACTION', 'SET_CUSTOM_STATE_ACTION', 'CHANGE_BUTTON_VISUALS_ACTION',
                'AUTO_UPDATE_EVENT'})
            if action['KEY_TYPE'] == 'SET_CUSTOM_STATE_ACTION':
                check(action['kSI'] == (keys[i] if i < 8 else mode))
    check(all(not t['A'] and not t['E'] for t in tiles[8:10]))
    check([t['A'][0]['kSV'] for t in tiles[10:]] == ['AUTO', 'Start'])
    check(tiles[10]['E'][0]['kTxt'] == '${value:_fx_drehung_r008_modus}')


def rotate(current, user_mode, instance, direction):
    result = current.copy()
    if user_mode == 'AUTO' and instance in current and direction in ('1','2'):
        result[instance] = {'1':'Hoch','2':'Quer'}[direction]
    return result


cases = 0
for left in ('Hoch','Quer'):
    for right in ('Hoch','Quer'):
        before = dict(A=left, B=right)
        for state in ('Start','AUTO'):
            for name in ('A','B'):
                for signal in ('1','2','?'):
                    after = rotate(before, state, name, signal)
                    for target in before:
                        expected = before[target]
                        if state == 'AUTO' and name == target and signal != '?':
                            expected = 'Hoch' if signal == '1' else 'Quer'
                        check(after[target] == expected)
                    cases += 1
pair = rotate(dict(A='Quer', B='Quer'), 'AUTO', 'A', '1')
check(rotate(pair, 'AUTO', 'B', '1') == dict(A='Hoch', B='Hoch'))
print(json.dumps(dict(**write(FILE, raw), cases=cases, same_direction=True)))
