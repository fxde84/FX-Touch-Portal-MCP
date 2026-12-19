"""Native Drehprobe für ein Tablet. Das vorhandene r006-Ereignis liefert die Richtung."""
import json
from pakete import OUTPUT, HERE, standardtaste, page, package, write, compact, check
from zustand_r004 import op
from ereignis_r006 import VALUES as SENSOR, ref
from nativ_r005 import KEYS, switch, value

FILE = OUTPUT / 'FX-Drehung-Auto-r007.tpz2'
PAGES = {'Quer': (4, '1', 'Hoch'), 'Hoch': (2, '2', 'Quer')}


def versioned(obj):
    # Gleiche Schalterlogik wie r005, eigene Titel, Wert-IDs und Seitenpfade.
    return json.loads(compact(obj).replace('r005', 'r007'))


MODE = versioned(value('Modus'))
MODE['STATE_DEFAULT_VALUE'] = 'Start'
VALUES = [versioned(value(k)) for k in KEYS] + [MODE]


def mode(text):
    return op('SET_CUSTOM_STATE_ACTION', kSI=MODE['STATE_ID'],
              kPN=MODE['STATE_PRETTY_NAME'], kSV=text)


def layout(side):
    cols, signal, other = PAGES[side]
    obj = page()
    obj.update(KEY_ID='fxrot07' + side.lower(), KEY_TITLE=f'FX Drehung {side} r007',
               KEY_ROWS=12 // cols, KEY_COLUMNS=cols, MAX=True, BTN_MARGIN=3)
    prefix = 'rot07' + side[0].lower()
    tiles = [versioned(switch(side, key, prefix)) for key in KEYS]
    marker = standardtaste(prefix+'side', side.upper(), background='102338')
    enabled = dict(vari=MODE['STATE_ID'], varp=MODE['STATE_PRETTY_NAME'],
                   varc='${value:' + MODE['STATE_ID'] + '}', cmp=0, lc=0, val='AUTO')
    marker['E'] = [
        op('ON_STATE_AWARENESS_CHANGE', KEY_STATE_CACHED_NAME='',
           KEY_STATE_DESCRIPTION='On state changes to', kPSC=False,
           KEY_IS_NOT_EQUAL=False, kCSC=0, KEY_STATE=signal,
           KEY_STATE_ID=SENSOR['Alle']['STATE_ID'], kICustom=True),
        op('EXTENDED_IF_STATEMENT', kL=[enabled]),
        op('GOTO_PAGE_ACTION', KEY_PAGE_NAME=f'\\FX Drehung {other} r007.tml'),
        op('LOGIC_IF_END_ACTION')]
    reading = standardtaste(prefix+'read', '–', background='193958')
    reading['E'] = [op('AUTO_UPDATE_EVENT', kTxt=ref('Alle'))]
    start = standardtaste(prefix+'start', 'Start', mode('AUTO'), background='007F69')
    start['E'] = [op('AUTO_UPDATE_EVENT', kTxt=enabled['varc'])]
    stop = standardtaste(prefix+'stop', 'Stop', mode('Start'), background='74344B')
    tiles.extend([marker, reading, start, stop])
    for i, tile in enumerate(tiles):
        obj['BUTTONS'][i // cols][i % cols] = tile
    return obj


def archive():
    data = dict(pages=[compact(layout(s)) for s in PAGES], values=VALUES, flows=[])
    check('r005' not in compact(data))
    return package([('version.json', dict(version=2)), ('data.json', data)])


if __name__ == '__main__':
    print(json.dumps(write(FILE, archive())))
