"""Eine lokale Touch-Portal-Seite mit unabhängigem nativen Vergleichswert."""
from base64 import b64encode, b64decode
from io import BytesIO
from zipfile import ZipFile
import json
import sys
from pakete import OUTPUT, HERE, standardtaste, page, package, write, compact, check
from bauen import color

FILE = OUTPUT / 'FX-Drehung-Zustand-r003.tpz2'
VALUE = dict(STATE_ID='_fx_drehung_r003_tp05', STATE_PRETTY_NAME='FX Drehung r003 TP 05',
             STATE_COLOR='#85edce', STATE_DEFAULT_VALUE='AUS', kiP=0, kT=0)
REF = '${value:' + VALUE['STATE_ID'] + '}'


def html():
    text = (HERE / 'web.html').read_text(encoding='utf-8')
    script = (HERE / 'speicher_r003.js').read_text(encoding='utf-8')
    check(text.count('<strong>FX / DREHPROBE</strong>') == 1 and text.count('</html>') == 1)
    return (text.replace("style-src 'unsafe-inline'", "style-src 'unsafe-inline'; script-src 'unsafe-inline'")
            .replace('<strong>FX / DREHPROBE</strong>', '<strong>Ohne Skript</strong><output>TP · –</output>')
            .replace('font-size:3.6vmin', 'font-size:3.2vmin')
            .replace('letter-spacing:.1em', 'letter-spacing:.02em')
            .replace('</html>', '<script>\n' + script + '</script>\n</html>')).encode()


def control(value):
    action = dict(KEY_TYPE='SET_CUSTOM_STATE_ACTION', kIEn=True, kSI=VALUE['STATE_ID'],
                  kPN=VALUE['STATE_PRETTY_NAME'], kSV=value)
    return standardtaste('rot03' + value.lower(), 'TP ' + value, action,
                         background='007F69' if value == 'EIN' else '34527D')


def layout():
    obj = page()
    obj.update(KEY_ID='fxrot03tp', KEY_TITLE='FX Drehung Zustand r003',
               KEY_ROWS=6, KEY_COLUMNS=3, MAX=True, BTN_MARGIN=2)
    grid = obj['BUTTONS']
    grid[0][1] = {}
    web = standardtaste('rot03web', '', background='0B1826')
    # Unbestätigte Ersetzung nur im Fragment, keine Veränderung der HTML-Nutzdaten.
    uri = 'data:text/html;base64,' + b64encode(html()).decode('ascii') + '#' + REF
    web.update(kCT=6, kWvU=uri, kWvZ=1, kWvKA=0, kWvRB=0, COLS=3, ROWS=5)
    grid[0][0] = web
    display = standardtaste('rot03read', '–', background='102338')
    display.update(TC=color('85EDCE'), E=[dict(KEY_TYPE='AUTO_UPDATE_EVENT', kIEn=True, kTxt=REF)])
    grid[5][:3] = [control('EIN'), display, control('AUS')]
    return obj


def inspect(raw):
    with ZipFile(BytesIO(raw)) as z:
        check(z.namelist() == ['version.json', 'data.json'] and z.testzip() is None)
        check(json.loads(z.read('version.json')) == {'version': 2})
        data = json.loads(z.read('data.json'))
        pages = data.pop('pages')
        check(data == {'values': [VALUE], 'flows': []} and len(pages) == 1)
    obj = json.loads(pages[0])
    check(obj == layout())
    grid = obj['BUTTONS']
    check(sum(bool(t) for row in grid for t in row) == 4)
    web = grid[0][0]
    check((web['kCT'], web['COLS'], web['ROWS']) == (6, 3, 5))
    uri, ref = web['kWvU'].split('#')
    check(uri.startswith('data:text/html;base64,') and ref == REF)
    check(b64decode(uri.split(',', 1)[1], validate=True) == html())
    return obj


def build():
    data = dict(pages=[compact(layout())], values=[VALUE], flows=[])
    raw = package([('version.json', dict(version=2)), ('data.json', data)])
    inspect(raw)
    report = write(FILE, raw)
    return inspect(FILE.read_bytes()), report


if __name__ == '__main__':
    obj, report = build()
    print(obj['BUTTONS'][0][0]['kWvU'] if sys.argv[1:] == ['--test-url'] else json.dumps(report))
