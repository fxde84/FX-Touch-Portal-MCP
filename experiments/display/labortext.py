"""HG04 · Nur lesende Prüfung oder genau ein fester Text für die Werkbank."""
import json
import socket
import sys

from probe import Channel, Stop, check, installed, local, page, tablet_id, unique
from werkbank import PLUGIN, STATE, TITLE, edit, initial, manifest

TEXT = {'change': 'Hallo', 'reset': 'Bereit'}


def pages(info, tablet):
    def alias(value):
        if value in [p + TITLE + '.tml' for p in ('', '/', '\\')]:
            return 'workbench'
        return page(value)

    check(info and info.get('type') == 'info' and info.get('status', 'paired') == 'paired'
          and str(info.get('pluginVersion')) == '1', 'pair')
    devices = info.get('currentPagePathSecondaryDevices')
    check(isinstance(devices, list) and len(devices) == 1
          and devices[0].get('tpDeviceId') == tablet, 'tablet')
    return dict(primary=alias(info.get('currentPagePathMainDevice')),
                secondary=alias(devices[0].get('currentPagePath')))


def guard(root):
    def doc(file, limit):
        check(file.is_file() and file.stat().st_size <= limit, 'file')
        return json.loads(file.read_text('utf-8-sig'), object_pairs_hook=unique)

    folder = root/'plugins'/'fxhgtext'
    check(doc(folder/'entry.tp', 8192) == manifest(), 'manifest')
    path = root/'pages'/(TITLE+'.tml')
    obj = doc(path, 256000)
    sample = edit(initial())
    check(all(obj[key] == sample[key] for key in ('KEY_TITLE', 'KEY_ROWS', 'KEY_COLUMNS',
                                                  'BG', 'BTN_MARGIN')), 'layout')
    for actual, expected in zip(obj['BUTTONS'][0][:3], sample['BUTTONS'][0][:3], strict=True):
        check(all(actual[key] == expected[key] for key in ('T', 'BG', 'TC', 'TS')), 'style')
        check(len(actual.get('E', [])) == len(expected['E']), 'events')
        check(len(actual.get('A', [])) == len(expected['A']), 'actions')
        for key in ('E', 'A'):
            for record, target in zip(actual.get(key, []), expected[key]):
                check(all(record.get(k) == v for k, v in target.items()), 'binding')
    check(path.read_bytes().count(STATE.encode()) == 1, 'state-count')
    others = [root/name for name in ('values.tp', 'events.dat', 'flows.dat')]
    others.extend(p for p in (root/'pages').rglob('*.tml') if p != path)
    others.extend(p for p in (root/'plugins').glob('*/entry.tp') if p != folder/'entry.tp')
    check(all(PLUGIN.encode() not in p.read_bytes() for p in others), 'foreign-reference')
    return tablet_id(root)


def send_once(channel, step, tablet, before, validate, result):
    check(step in TEXT, 'step')
    check(before['primary'] == 'workbench' and before['secondary'] in ('lab', 'workbench'),
          'start')
    channel.send(dict(type='pair', id=PLUGIN))
    info = channel.receive(4)
    check(info and info.get('pluginId', PLUGIN) == PLUGIN, 'plugin')
    check(pages(info, tablet) == before, 'changed')
    check(validate() == tablet and channel.receive(.4) is None, 'context')
    result['attempted'] = True
    channel.send(dict(type='stateUpdate', id=STATE, value=TEXT[step]))
    result['sent'] = True
    check(channel.receive(1) is None, 'message')


def observe(tablet):
    with local() as conn:
        channel = Channel(conn)
        info = channel.request_info()
        check(channel.receive(.25) is None, 'unstable')
        return pages(info, tablet)


def run(step, result):
    check(step in ('inspect', *TEXT), 'mode')
    root = installed()
    tablet = guard(root)
    result['before'] = observe(tablet)
    if step == 'inspect':
        return
    with socket.create_connection(('127.0.0.1', 12136), timeout=3) as sock:
        send_once(Channel(sock), step, tablet, result['before'], lambda: guard(root), result)
    result['after'] = observe(tablet)
    check(result['before'] == result['after'] and guard(root) == tablet, 'end')


if __name__ == '__main__':
    result = dict(attempted=False, sent=False)
    try:
        check(len(sys.argv) == 2, 'arguments')
        run(sys.argv[1], result)
    except Stop as exc:
        result['error'] = str(exc)
    except Exception:
        result['error'] = 'unavailable'
    print(json.dumps(result))
    sys.exit(int('error' in result))
