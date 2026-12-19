"""Kontrolliert beide Windows-Exporte gegen den geprüften r008-Aufbau."""
import _pages
import json
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from instanz_r008 import archive, check
from pakete import ROOT

SOURCE = ROOT / '.local' / 'exports' / 'orientation'
FOLDER = SOURCE / 'export-r008'
TPZ = 'FX-Drehung-r008.tpz2'
TPE = 'FX-r008-Drehung-je-Instanz.tpe'
OUT = SOURCE / 'FX-Drehung-r008-Import.zip'


def pages(raw):
    with ZipFile(BytesIO(raw)) as z:
        check(sorted(z.namelist()) == ['data.json', 'version.json'] and z.testzip() is None)
        check(json.loads(z.read('version.json')) == {'version': 2})
        data = json.loads(z.read('data.json'))
    check(set(data) == {'pages', 'values', 'flows'} and data['flows'] == [])
    check(len(data['pages']) == 2 and len(data['values']) == 9)
    return [json.loads(p) for p in data['pages']], sorted(data['values'], key=lambda x: x['STATE_ID'])


def tiles(page):
    return [b for row in page['BUTTONS'] for b in row if b]


def verify(raw, event):
    actual, values = pages(raw)
    expected, reference = pages(archive())
    check(values == reference)
    for a, b in zip(actual, expected):
        check(all(a[k] == b[k] for k in ('KEY_TITLE', 'KEY_COLUMNS', 'KEY_ROWS')))
        check(len(tiles(a)) == 12)
        for x, y in zip(tiles(a), tiles(b)):
            for action in x['A'] + x['E']:
                if action['KEY_TYPE'] == 'CHANGE_BUTTON_VISUALS_ACTION':
                    for field in ('kiTF', 'kiTOH', 'kiTOV', 'KEY_IS_CHANGE_BG_COLOR_RAW'):
                        check(action.pop(field, False) is False)
            check(all(x[k] == y[k] for k in ('T', 'A', 'E', 'C', 'kCT')))
            check(not x.get('kWvU'))
    check(set(event) == {'events', 'states'} and not event['states'] and len(event['events']) == 1)
    entry = json.loads(event['events'][0])
    e = entry['eventObject']
    check(entry['name'] == e['name'] == 'FX r008 Drehung je Instanz' and e['isEnabled'])
    check(e['event'] == {'KEY_TYPE': 'DEVICE_ROTATED_EVENT', 'kIEn': True})
    check(e['cooldown'] == 0 and not e['cooldownflow'] and e['kQ'] == -1)
    flow = e['flow']
    check(len(flow) == 7 and all(a['kIEn'] for a in flow))
    check(flow[0]['KEY_TYPE'] == 'SET_CUSTOM_STATE_ACTION' and flow[0]['kSI'] == '$local{state01}')
    check(flow[0]['kSV'] == '${value:_fx_drehung_r008_modus}')
    for offset, direction, page in [(1, '1', actual[1]), (4, '2', actual[0])]:
        cond, go, end = flow[offset:offset+3]
        check(cond['KEY_TYPE'] == 'EXTENDED_IF_STATEMENT')
        check(all(c['varc'] == c['vari'] for c in cond['kL']))
        check([(c['vari'], c['val'], c['cmp'], c['lc']) for c in cond['kL']] == [
            ('$local{DeviceRotationOrientation}', direction, 0, 1),
            ('$local{state01}', 'AUTO', 0, 0)])
        check(go['KEY_TYPE'] == 'GOTO_PAGE_ON_DEVICE_ACTION')
        check(go['kDI'] == '$local{DeviceRotationInstanceName}')
        check(go['kPP'] == '\\' + page['KEY_TITLE'] + '.tml')
        check(end['KEY_TYPE'] == 'LOGIC_IF_END_ACTION')


def negative_checks(raw, native_event):
    for bad_path, bad_value in [
            ((0, 'kSV'), '${value:_fx_drehung_r007_modus}'),
            ((1, 'kL', 0, 'val'), '2'),
            ((2, 'kDI'), 'fixed'),
            ((4, 'kL', 1, 'val'), 'Start'),
            ((5, 'kPP'), '\\FX Drehung Hoch r008.tml')]:
        event = json.loads(native_event)
        obj = json.loads(event['events'][0])
        target = obj['eventObject']['flow']
        for field in bad_path[:-1]:
            target = target[field]
        target[bad_path[-1]] = bad_value
        event['events'][0] = json.dumps(obj)
        try:
            verify(raw, event)
        except ValueError:
            continue
        raise AssertionError(bad_path)


if __name__ == '__main__':
    files = {name: (FOLDER / name).read_bytes() for name in ('Import.txt', TPZ, TPE)}
    verify(files[TPZ], json.loads(files[TPE]))
    negative_checks(files[TPZ], files[TPE])
    buf = BytesIO()
    with ZipFile(buf, 'w') as z:
        for name, raw in files.items():
            z.writestr(ZipInfo(name), raw, compress_type=ZIP_DEFLATED)
    if not OUT.exists():
        with OUT.open('xb') as f:
            f.write(buf.getvalue())
    check(OUT.read_bytes() == buf.getvalue())
    with ZipFile(OUT) as z:
        check(z.namelist() == list(files) and z.testzip() is None)
        check(all(z.read(name) == raw for name, raw in files.items()))
        verify(z.read(TPZ), json.loads(z.read(TPE)))
    print(OUT.name, OUT.stat().st_size, sha256(OUT.read_bytes()).hexdigest())
