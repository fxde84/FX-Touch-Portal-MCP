"""Feste Schalt- und Rückkehrfolgen direkt aus dem r004-Archiv."""
import _pages
from copy import deepcopy
from zustand_r004 import build, archive, check, inspect, VALUE, TITLE, REF, color

obj, report = build()
grid = obj['BUTTONS']
button, display, reset = grid[3][:3]
web = grid[0][0]
check(not web['A'] and not web['E'] and not display['A'])
check(display['E'] == [dict(KEY_TYPE='AUTO_UPDATE_EVENT', kIEn=True, kTxt=REF)])
check(VALUE['STATE_ID'] == '_fx_drehung_r004_tp05')
check(VALUE['STATE_DEFAULT_VALUE'] == 'AUS')
check(button['BG'] == color('2766C7'))
groups = {}
for item in button['E']:
    if item['KEY_TYPE'] == 'ON_PAGE_CHANGED_EVENT':
        check(item['kP'] == '\\' + TITLE + '.tml')
        key = 'open'
    elif item['KEY_TYPE'] == 'ON_STATE_AWARENESS_CHANGE':
        check(item['KEY_STATE_ID'] == VALUE['STATE_ID'] and not item['KEY_IS_NOT_EQUAL'])
        key = item['KEY_STATE']
    else:
        groups[key].append(item)
        continue
    check(item['kIEn'] and key not in groups)
    groups[key] = []
check(set(groups) == {'open', 'EIN', 'AUS'})


def run(actions, state, bg, allow_write=False):
    active = True
    for cmd in actions:
        kind = cmd['KEY_TYPE']
        check(cmd['kIEn'] is True)
        if kind == 'EXTENDED_IF_STATEMENT':
            condition, = cmd['kL']
            check(condition['vari'] == VALUE['STATE_ID'] and condition['cmp'] == 0)
            active = state == condition['val']
        elif kind == 'LOGIC_IF_END_ACTION':
            active = True
        elif kind == 'SET_CUSTOM_STATE_ACTION':
            check(allow_write and cmd['kSI'] == VALUE['STATE_ID'])
            check(cmd['kSV'] in ('EIN', 'AUS', 'WECHSEL'))
            if active:
                state = cmd['kSV']
        elif kind == 'CHANGE_BUTTON_VISUALS_ACTION':
            check(cmd['KEY_IS_CHANGE_BG_COLOR'] and cmd['KEY_TITLE'] == '05')
            if active:
                bg = cmd['KEY_START_COLOR']
        else:
            raise AssertionError(kind)
    return state, bg


colors = {'EIN': color('007F69'), 'AUS': color('2766C7')}
for before, after in [('AUS','EIN'), ('EIN','AUS'), ('WECHSEL','AUS')]:
    check(run(button['A'], before, None, True) == (after, colors[after]))
for current, bg in colors.items():
    check(run(groups['open'], current, None) == (current, bg))
    check(run(groups[current], current, None) == (current, bg))
    check(run(reset['A'], current, bg, True)[0] == 'AUS')
check(run(button['A'], 'unbekannt', None, True) == ('unbekannt', None))
# Negativkontrolle: Bei Verlust der Farbe ohne Ereignis kann nur der Text stimmen.
check(run([], 'EIN', button['BG']) == ('EIN', colors['AUS']))
for target in ('write', 'display', 'load', 'web'):
    modified = deepcopy(obj)
    cells = modified['BUTTONS']
    if target == 'write':
        cells[3][0]['A'][1]['kSI'] = 'fremd'
    elif target == 'display':
        cells[3][1]['E'][0]['kTxt'] = 'EIN'
    elif target == 'load':
        cells[3][0]['E'][0]['kP'] = 'fremd'
    else:
        cells[0][0]['kWvU'] = 'about:blank'
    try:
        inspect(archive(modified))
    except ValueError:
        continue
    raise AssertionError(target)
print('Umschalten, Farbaufbau, Reset, Unterbrechung, fehlendes Ereignis und 4 Archivfehler geprüft')
