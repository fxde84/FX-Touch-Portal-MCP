"""Native Einzelprobe für Druckquelle, Buttonoptik und getrennte Schaltwerte."""
import json
from pakete import OUTPUT, HERE, standardtaste, page, package, write, compact
from zustand_r004 import op, appearance, COLORS
from bauen import color

FILE = OUTPUT / 'FX-Tastenprobe-r009.tpz2'
TITLE = 'FX Tastenprobe r009'
ORIGIN = '$local{OnPressedDeviceId}'
DEFAULT = {'IdA': 'frei', 'IdB': 'frei', 'A': 'A frei', 'B': 'B frei',
           'Quelle': 'Noch kein Druck', 'Taste': 'Taste –'}
VALUES = {k: dict(STATE_ID='_fx_drehung_r009_' + k.lower(),
                  STATE_PRETTY_NAME='FX Tastenprobe r009 ' + k, STATE_COLOR='#85edce',
                  STATE_DEFAULT_VALUE=v, kiP=0, kT=0) for k, v in DEFAULT.items()}


def ref(key):
    return '$' + '{value:' + VALUES[key]['STATE_ID'] + '}'


def put(key, text):
    v = VALUES[key]
    return op('SET_CUSTOM_STATE_ACTION', kSI=v['STATE_ID'], kPN=v['STATE_PRETTY_NAME'], kSV=text)


def equals(key, text):
    v = VALUES[key]
    return op('EXTENDED_IF_STATEMENT', kL=[dict(vari=v['STATE_ID'], varp=v['STATE_PRETTY_NAME'],
                                               varc=ref(key), cmp=0, lc=0, val=text)])


def slot(key):
    # Beide Treffer bleiben sichtbar, auch wenn beide Geräte dieselbe ID liefern.
    return [equals('Id' + key, ORIGIN),
            equals(key, key + ' AUS'), put(key, key + ' EIN'),
            op('LOGIC_ELSE_ACTION'), put(key, key + ' AUS'),
            op('LOGIC_IF_END_ACTION'), op('LOGIC_IF_END_ACTION')]


def press():
    # Der native Schalter liest ausschließlich seinen eigenen Status.
    return [put('Quelle', '05 · ' + ORIGIN),
            op('LOGIC_IF_ACTION', KEY_STATE_TRUEFALSE=False, KEY_STATE_VALUE_TYPE=0,
               KEY_STATE_COMPARISON='=', KEY_STATE_DISPLAY_NAME='',
               KEY_STATE_STRING_VALUE='Off', KEY_STATE_NAME='self'),
            op('LOGIC_SET_BUTTON_STATE_ACTION', KEY_STATE_TRUEFALSE=True),
            appearance('05 EIN', COLORS['EIN']), put('Taste', 'Taste EIN'),
            op('LOGIC_ELSE_ACTION'),
            op('LOGIC_SET_BUTTON_STATE_ACTION', KEY_STATE_TRUEFALSE=False),
            appearance('05 AUS', COLORS['AUS']), put('Taste', 'Taste AUS'),
            op('LOGIC_IF_END_ACTION'), *slot('A'), *slot('B')]


def bind(key):
    return standardtaste('rot09bind' + key, key + ' merken', put('Id' + key, ORIGIN),
                         put('Quelle', key + ' · ' + ORIGIN), put(key, key + ' AUS'),
                         background='365780')


def readout(key, width=1):
    t = standardtaste('rot09' + key, DEFAULT[key], background='132C46')
    t.update(COLS=width, TS=16 if width > 1 else 21, TC=color('90F2DE'),
             E=[op('AUTO_UPDATE_EVENT', kTxt=ref(key))])
    return t


def layout():
    obj = page()
    obj.update(KEY_ID='fxrot09probe', KEY_TITLE=TITLE, KEY_ROWS=4, KEY_COLUMNS=3,
               MAX=True, BTN_MARGIN=3)
    grid = obj['BUTTONS']
    grid[0][:3] = [bind('A'), standardtaste('rot09test', '05 AUS', *press()), bind('B')]
    grid[1][:3] = [readout(k) for k in ('A', 'Taste', 'B')]
    grid[2][0] = readout('Quelle', 3)
    # Leeren löscht die Zuordnung und Messwerte, lässt den nativen Schalter in Ruhe.
    grid[3][0] = standardtaste('rot09clear', 'Leeren',
                               *(put(k, v) for k, v in DEFAULT.items()), background='793C57')
    main = standardtaste('rot09main', 'Zurück zu Main',
                         op('GOTO_PAGE_ACTION', KEY_PAGE_NAME='\\(main).tml'), background='24556D')
    main.update(COLS=2)
    grid[3][1] = main
    return obj


def archive():
    data = dict(pages=[compact(layout())], values=list(VALUES.values()), flows=[])
    return package([('version.json', dict(version=2)), ('data.json', data)])


if __name__ == '__main__':
    print(json.dumps(write(FILE, archive())))
