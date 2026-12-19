"""Archivmodell. Die Neuinitialisierung des Anzeigefelds wird explizit simuliert."""
import _pages
from zustand_r003 import build, inspect, compact, check, VALUE, package
from copy import deepcopy

obj, report = build()
grid = obj['BUTTONS']
on, label, off = grid[5][:3]
ref = '${value:_fx_drehung_r003_tp05}'
check(not grid[0][0]['A'] and not grid[0][0]['E'] and not label['A'])
check(label['E'] == [dict(KEY_TYPE='AUTO_UPDATE_EVENT', kIEn=True, kTxt=ref)])
states = {VALUE['STATE_ID']: VALUE['STATE_DEFAULT_VALUE']}
trace = []
for action, expected in [(None, 'AUS'), (on, 'EIN'), (None, 'EIN'), (None, 'EIN'),
                         (off, 'AUS'), (None, 'AUS')]:
    if action:
        cmd, = action['A']
        check(cmd['KEY_TYPE'] == 'SET_CUSTOM_STATE_ACTION' and cmd['kIEn'] is True)
        check(cmd['kSI'] in states and cmd['kSV'] in ('EIN', 'AUS'))
        states[cmd['kSI']] = cmd['kSV']
    value = states[label['E'][0]['kTxt'][8:-1]]
    check(value == expected)
    trace.append(value)
print('Wertmodell', trace)
for fault in ('foreign', 'script', 'target', 'flow', 'label'):
    copy = deepcopy(obj)
    cells = copy['BUTTONS']
    if fault == 'foreign':
        cells[5][0]['A'][0]['kSI'] = 'foreign'
    if fault == 'script':
        cells[0][0]['kWvU'] = 'about:blank'
    if fault == 'target':
        cells[5][2]['A'][0]['kSV'] = 'EIN'
    if fault == 'label':
        cells[5][1]['E'][0]['kTxt'] = 'EIN'
    data = dict(pages=[compact(copy)], values=[VALUE], flows=[{}] if fault == 'flow' else [])
    try:
        inspect(package([('version.json', dict(version=2)), ('data.json', data)]))
    except ValueError:
        continue
    raise AssertionError(fault)
print('5 manipulierte Archivvarianten abgelehnt')
