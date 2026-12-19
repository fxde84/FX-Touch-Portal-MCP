"""Nur Archiv und Modell. Eine physische Drehung wird nicht als Seitenaufruf vorausgesetzt."""
import _pages
from copy import deepcopy
import json
from nativ_r005 import build, archive, inspect, check, color

pages, report = build()
names = ['FX Drehung Quer r005', 'FX Drehung Hoch r005']
ids = [f'_fx_drehung_r005_{i:02}' for i in range(1, 9)]
counter = '_fx_drehung_r005_aufrufe'
colors = {'EIN': color('007F69'), 'AUS': color('2766C7')}
layouts = []


def separate(events):
    result = {}
    for item in events:
        check(item['kIEn'] is True)
        if item['KEY_TYPE'] in ('ON_PAGE_CHANGED_EVENT', 'ON_STATE_AWARENESS_CHANGE'):
            key = item.get('kP') or (item['KEY_STATE_ID'], item['KEY_STATE'])
            check(key not in result)
            result[key] = []
        else:
            result[key].append(item)
    return result


for i, obj in enumerate(pages):
    cols = (4, 2)[i]
    check(obj['KEY_TITLE'] == names[i] and obj['KEY_COLUMNS'] == cols)
    check(obj['KEY_ROWS'] == 12 // cols)
    grid = obj['BUTTONS']
    tiles = [grid[j // cols][j % cols] for j in range(12)]
    check(all(tiles))
    switches = tiles[:8]
    marker, shown, reset, nav = tiles[8:]
    path = '\\' + names[i] + '.tml'
    check(marker['T'] == ('QUER', 'HOCH')[i])
    check(nav['T'] == ('FX5 Hoch', 'FX5 Quer')[i])
    check(not marker['A'] and not shown['A'] and not nav['E'])
    go, = nav['A']
    check(go == dict(KEY_TYPE='GOTO_PAGE_ACTION', kIEn=True, KEY_PAGE_NAME='\\'+names[1-i]+'.tml'))
    count, = separate(marker['E'])[path]
    check(count['KEY_TYPE'] == 'CALCULATE_STATES_ACTION' and count['kV'] == '1' and count['kC'] == 1)
    check(json.loads(count['kS1'])['STATE_ID'] == counter)
    check(shown['E'][0]['kTxt'] == count['kS2'] == '$' + '{value:' + counter + '}')
    check([a['kSI'] for a in reset['A']] == ids)
    check(all(a['kSV'] == 'AUS' for a in reset['A']))
    groups = [separate(t['E']) for t in switches]
    for j, g in enumerate(groups):
        check(set(g) == {path, (ids[j], 'EIN'), (ids[j], 'AUS')})
    layouts.append((path, switches, groups))


def execute(commands, before, j, press=False):
    state = before
    bg = None
    enabled = True
    for cmd in commands:
        kind = cmd['KEY_TYPE']
        check(cmd['kIEn'] is True)
        if kind == 'EXTENDED_IF_STATEMENT':
            cond, = cmd['kL']
            check(cond['vari'] == ids[j] and cond['cmp'] == 0)
            check(cond['varc'] == '$' + '{value:' + ids[j] + '}')
            enabled = state == cond['val']
        elif kind == 'LOGIC_IF_END_ACTION':
            enabled = True
        elif kind == 'SET_CUSTOM_STATE_ACTION':
            check(press and cmd['kSI'] == ids[j])
            if enabled:
                state = cmd['kSV']
        elif kind == 'CHANGE_BUTTON_VISUALS_ACTION':
            check(cmd['KEY_TITLE'] == f'{j+1:02}' and cmd['KEY_IS_CHANGE_BG_COLOR'])
            if enabled:
                bg = cmd['KEY_START_COLOR']
        else:
            raise AssertionError(kind)
    return state, bg


def entry(side, states):
    path, _, groups = layouts[side]
    for j, state in enumerate(states):
        check(execute(groups[j][path], state, j) == (state, colors[state]))


presses = 0
for mask in range(256):
    initial = ['EIN' if mask & (1 << j) else 'AUS' for j in range(8)]
    for src in (0, 1):
        dst = 1 - src
        entry(src, initial)
        entry(dst, initial)
        for j in range(8):
            expected = 'AUS' if initial[j] == 'EIN' else 'EIN'
            commands = layouts[dst][1][j]['A']
            check(execute(commands, initial[j], j, True) == (expected, colors[expected]))
            changed = initial.copy()
            changed[j] = expected
            for _, _, groups in layouts:
                check(execute(groups[j][(ids[j], expected)], expected, j) == (expected, colors[expected]))
            entry(src, changed)
            presses += 1
for side in (0, 1):
    for j in range(8):
        check(execute(layouts[side][1][j]['A'], 'WECHSEL', j, True) == ('AUS', colors['AUS']))
for fault in ('target', 'value', 'extra-goto', 'web', 'count'):
    bad = deepcopy(pages)
    grid = bad[0]['BUTTONS']
    if fault == 'target':
        grid[2][3]['A'][0]['KEY_PAGE_NAME'] = '\\fremd.tml'
    if fault == 'value':
        grid[0][0]['A'][1]['kSI'] = ids[1]
    if fault == 'extra-goto':
        grid[2][0]['E'].append(grid[2][3]['A'][0])
    if fault == 'web':
        grid[1][0]['kCT'] = 6
    if fault == 'count':
        grid[2][0]['E'][1]['kV'] = '2'
    try:
        inspect(archive(bad))
    except ValueError:
        continue
    raise AssertionError(fault)
print('256 Kombinationen je Richtung,', presses, 'Schaltproben mit Rueckweg, 5 Archivfehler abgewiesen')
