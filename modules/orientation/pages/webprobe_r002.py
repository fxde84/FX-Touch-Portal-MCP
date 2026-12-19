"""Separate Webprobe ohne Touch-Portal-Verbindung. Web r001 bleibt bytegleich."""
from base64 import b64encode, b64decode
from io import BytesIO
from zipfile import ZipFile
import json
import sys
from pakete import OUTPUT, HERE, layout, compact, package, write, check

FILE = OUTPUT / 'FX-Drehung-Web-r002.tpz2'


def html():
    text = (HERE / 'web.html').read_text(encoding='utf-8')
    script = (HERE / 'auswahl.js').read_text(encoding='utf-8')
    check(text.count('<strong>FX / DREHPROBE</strong>') == 1 and text.count('</html>') == 1)
    return (text.replace("style-src 'unsafe-inline'", "style-src 'unsafe-inline'; script-src 'unsafe-inline'")
            .replace('FX / DREHPROBE', 'Ohne Skript')
            .replace('</html>', '<script>\n' + script + '</script>\n</html>')).encode()


def build():
    obj = layout('web')
    obj.update(KEY_ID='fxrot02web', KEY_TITLE='FX Drehung Web r002')
    field = obj['BUTTONS'][0][0]
    field.update(id='fxlab01rotweb02', kWvU='data:text/html;base64,' + b64encode(html()).decode('ascii'))
    raw = package([('version.json', dict(version=2)),
                   ('data.json', dict(pages=[compact(obj)], values=[], flows=[]))])
    report = write(FILE, raw)
    with ZipFile(BytesIO(FILE.read_bytes())) as z:
        check(z.namelist() == ['version.json', 'data.json'] and z.testzip() is None)
        data = json.loads(z.read('data.json'))
        check(not data['values'] and not data['flows'] and len(data['pages']) == 1)
        page = json.loads(data['pages'][0])
        check(page == obj and page['KEY_ROWS'] == page['KEY_COLUMNS'] == 1 and page['MAX'])
        tile, = [t for row in page['BUTTONS'] for t in row if t]
        check(tile['kCT'] == 6 and not tile['A'] and not tile['E'] and not tile['C'])
        uri = tile['kWvU']
        check(b64decode(uri.split(',', 1)[1], validate=True) == html())
    return uri, report


if __name__ == '__main__':
    uri, report = build()
    print(uri if sys.argv[1:] == ['--test-url'] else json.dumps(report))
