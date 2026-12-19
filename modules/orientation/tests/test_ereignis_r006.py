"""Alle Empfangskombinationen simulieren, ohne TP-Ereignisse vorauszusetzen."""
import _pages
from copy import deepcopy
from itertools import product
import json
from ereignis_r006 import archive, build, check, inspect, VALUES

pages, report = build()
initial = {v['STATE_ID']: v['STATE_DEFAULT_VALUE'] for v in VALUES.values()}
check(len(initial) == 4 and all(key.startswith('_fx_rot06_') for key in initial))


def execute(actions, states, plus=True):
    enabled = True
    for cmd in actions:
        kind = cmd['KEY_TYPE']
        check(cmd['kIEn'])
        if kind == 'EXTENDED_IF_STATEMENT':
            cond, = cmd['kL']
            check(cond['cmp'] == 0 and cond['varc'] == '$' + '{value:' + cond['vari'] + '}')
            enabled = states[cond['vari']] == cond['val']
        elif kind == 'LOGIC_IF_END_ACTION':
            enabled = True
        elif kind == 'SET_CUSTOM_STATE_ACTION':
            check(cmd['kSI'] in states)
            if enabled:
                states[cmd['kSI']] = cmd['kSV']
        elif kind == 'CALCULATE_STATES_ACTION':
            key = json.loads(cmd['kS1'])['STATE_ID']
            check(cmd['kC'] == 1 and cmd['kS2'] == '$' + '{value:' + key + '}')
            if plus:
                states[key] = str(int(states[key]) + int(cmd['kV']))
        else:
            raise AssertionError(kind)


def read(grid, states):
    return [states[t['E'][0]['kTxt'][8:-1]] for t in grid[1][:4]]


cases = 0
for i in (0, 1):
    src = pages[i]['BUTTONS']
    dst = pages[1-i]['BUTTONS']
    title = pages[1-i]['KEY_TITLE']
    path = '\\' + title + '.tml'
    check(src[2][2]['A'] == [dict(KEY_TYPE='GOTO_PAGE_ACTION', kIEn=True, KEY_PAGE_NAME=path)])
    events = [t['E'] for t in dst[0][1:4]]
    check([seq[0]['kP'] for seq in events] == [path, title, '*'])
    for plus, a, b, c in product((False, True), repeat=4):
        states = initial.copy()
        for seq in events:
            check(seq[0]['KEY_TYPE'] == 'ON_PAGE_CHANGED_EVENT')
            execute(seq[1:], states)
        check(states == initial)
        execute(src[0][0]['A'], states, plus)
        number = '1' if plus else '0'
        check(read(src, states) == [number, '?', '?', '?'])
        for hit, seq in zip((a, b, c), events):
            if hit:
                execute(seq[1:], states)
                execute(seq[1:], states)
        check(read(dst, states) == [number] + ['JA' if hit else '?' for hit in (a, b, c)])
        execute(dst[0][0]['A'], states)
        check(read(dst, states) == [str(int(number)+1), '?', '?', '?'])
        execute(dst[2][1]['A'], states)
        check(states == initial)
        cases += 1
for fault in ('foreign', 'event-navigation', 'filter', 'flow-target'):
    changed = deepcopy(pages)
    grid = changed[0]['BUTTONS']
    if fault == 'foreign':
        grid[0][0]['A'][0]['kSI'] = 'other'
    elif fault == 'event-navigation':
        grid[0][1]['E'].extend(grid[2][2]['A'])
    elif fault == 'filter':
        grid[0][3]['E'][0]['kP'] = 'wrong'
    else:
        grid[2][2]['A'][0]['KEY_PAGE_NAME'] = 'other'
    try:
        inspect(archive(changed))
    except ValueError:
        continue
    raise AssertionError(fault)
print(cases, 'Modellfaelle, 4 Archivfehler abgewiesen, kein Geraetezugriff')
