"""HG05 · Feste Anzeigeprofile für drei passive ST01-Felder. Nur Paketbau."""
from base64 import b64encode
from hashlib import sha256
from io import BytesIO
import json
from struct import pack
from zipfile import ZipFile
from zlib import compress, crc32

from werkbank import OUTPUT, HERE, archive, package
from standardtaste import READY, DOWN, appearance, page, standardtaste

TITLE = 'FX Anzeige r001'
NAME = 'FX HG Anzeige'
PLUGIN = 'de.fxde84.fxhgvisual'
PHASE = PLUGIN + '.phase'
MEMBER = 'fxhgvisual/entry.tp'
MODULE = OUTPUT/'FX-HG-Anzeige-r001.tpp'
PAGE = OUTPUT/'FX-Anzeige-r001.tpz2'
STEPS = {'color': 'Farbe', 'icon': 'Symbol', 'group': 'Gruppe', 'reset': 'Basis'}
ICONS = {'ring': 'Ring', 'plus': 'Plus'}


def png(shape):
    """Neutrale 96 × 96 RGBA-Prüfmuster ohne Metadaten oder Dateizugriff."""
    def chunk(tag, data):
        return pack('>I', len(data)) + tag + data + pack('>I', crc32(tag + data))

    def pixel(x, y):
        if shape == 'ring':
            return 25**2 <= x*x + y*y <= 37**2
        if shape == 'plus':
            return min(abs(x), abs(y)) <= 7 and max(abs(x), abs(y)) <= 37
        raise ValueError('shape')

    rows = bytearray()
    for y in range(-48, 48):
        rows.append(0)
        for x in range(-48, 48):
            alpha = sum(pixel(x+i, y+j) for i in (.25, .75) for j in (.25, .75))
            rows.extend((255, 255, 255, round(255 * alpha / 4)))
    header = pack('>IIBBBBB', 96, 96, 8, 6, 0, 0, 0)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header)
            + chunk(b'IDAT', compress(rows, 9)) + chunk(b'IEND', b''))


def manifest():
    states = [dict(id=PHASE, type='choice', desc='HG05 Anzeige', default='Start',
                   valueChoices=['Start', *STEPS.values()])]
    for key, name in ICONS.items():
        states.append(dict(id=PLUGIN+'.'+key, type='text', desc='HG05 '+name,
                           default=b64encode(png(key)).decode('ascii')))
    group = dict(id=PLUGIN+'.lab', name=NAME, states=states, events=[], actions=[], connectors=[])
    return dict(api=10, version=1, id=PLUGIN, name=NAME, categories=[group])


def events(column):
    rows = []
    for step, value in STEPS.items():
        if (step == 'color' and column != 0) or (step == 'icon' and column != 1):
            continue
        rows.append(dict(KEY_TYPE='ON_STATE_AWARENESS_CHANGE', kIEn=True,
                         KEY_STATE_ID=PHASE, KEY_STATE=value, KEY_IS_NOT_EQUAL=False,
                         KEY_STATE_CACHED_NAME='', KEY_STATE_DESCRIPTION='On state changes to',
                         kPSC=True, kICustom=False, kCSC=0))
        if column in (0, 2):
            change = appearance('', DOWN if step in ('color', 'group') else READY)
            change.update(KEY_IS_CHANGE_TITLE=False)
            rows.append(change)
        if column in (1, 2):
            key = 'plus' if step in ('icon', 'group') else 'ring'
            rows.append(dict(KEY_TYPE='PLUGIN_VISUALS_CHANGE', kIEn=True, kCT=3,
                             kSI=PLUGIN+'.'+key, kSS='HG05 '+ICONS[key]))
    return rows


def layout():
    obj = page()
    obj.update(KEY_ID='fxlabvisual01', KEY_TITLE=TITLE, BTN_MARGIN=3)
    for i, label in enumerate(('Farbe', '', '')):
        button = standardtaste('hg05'+str(i), label)
        button['E'] = events(i)
        if i:
            button.update(ITS=False, IiS=True)
        obj['BUTTONS'][0][i] = button
    return obj


def build():
    return build_pair(MODULE, MEMBER, manifest(), PAGE, layout())


def build_pair(module, member, spec, target, obj):
    result = {}
    for path, data, members in (
        (module, package([(member, spec)]), [member]),
        (target, archive(obj), ['version.json', 'data.json']),
    ):
        if not path.exists():
            with path.open('xb') as f:
                f.write(data)
        if path.is_symlink() or path.stat().st_size != len(data) or path.read_bytes() != data:
            raise ValueError('Abweichendes Archiv bleibt erhalten')
        with ZipFile(BytesIO(data)) as z:
            if z.namelist() != members or z.testzip() is not None:
                raise ValueError('Archivstruktur')
        result[path.suffix] = dict(bytes=len(data), sha256=sha256(data).hexdigest(),
                                   members=members)
    return result


if __name__ == '__main__':
    print(json.dumps(build()))
