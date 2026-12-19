"""HG05/HG06 · Lokale Prüfung oder genau ein fester Darstellungswechsel."""
import json
import socket
import sys

from anzeige import PHASE, PLUGIN, STEPS, TITLE, layout, manifest
from probe import Channel, Stop, check, check_info, installed, local, page, tablet_id, unique

EXPECTED = dict(primary='display', secondary='lab')
BOTH = dict(primary='display', secondary='display')


def arguments(args):
    both = args[:1] == ['--both']
    if both:
        args = args[1:]
    check(len(args) == 1 and args[0] in ('inspect', *STEPS), 'arguments')
    return args[0], both


def guard(root):
    check_display(root, 'fxhgvisual', manifest(), layout())
    ident = tablet_id(root)
    check(isinstance(ident, str) and 0 < len(ident) <= 128 and ident.strip() == ident, 'device')
    return ident


def check_display(root, folder, spec, expected):
    entry = root/'plugins'/folder/'entry.tp'
    path = root/'pages'/(expected['KEY_TITLE']+'.tml')
    plugin = spec['id']

    def doc(file, limit):
        check(file.resolve() == file and file.is_file() and file.stat().st_size <= limit, 'file')
        return json.loads(file.read_text('utf-8-sig'), object_pairs_hook=unique)

    check(doc(entry, 8192) == spec, 'manifest')
    obj = doc(path, 256000)
    check(all(obj.get(k) == v for k, v in expected.items() if k not in ('BUTTONS', 'KEY_ID')),
          'layout')
    for row, sample in zip(obj['BUTTONS'], expected['BUTTONS'], strict=True):
        for actual, target in zip(row, sample, strict=True):
            if not target:
                check(not actual, 'hidden')
                continue
            check(all(actual.get(k) == v for k, v in target.items() if k not in ('E', 'id')),
                  'button')
            check(not any(v for k, v in actual.items() if isinstance(v, list) and k != 'E'),
                  'extra-action')
            check(len(actual['E']) == len(target['E']), 'events')
            for record, wanted in zip(actual['E'], target['E']):
                if record == wanted:
                    continue
                # 4.7 Build 2 lässt den inaktiven leeren Titel weg und ergänzt vier Schalter.
                check(wanted['KEY_TYPE'] == 'CHANGE_BUTTON_VISUALS_ACTION'
                      and wanted['KEY_IS_CHANGE_TITLE'] is False
                      and wanted['KEY_TITLE'] == '', 'binding')
                saved = dict(wanted, kiTF=False, kiTOV=False, kiTOH=False,
                             KEY_IS_CHANGE_BG_COLOR_RAW=False)
                del saved['KEY_TITLE']
                check(record == saved, 'binding')
    check(json.dumps(obj).count(plugin) == json.dumps(expected).count(plugin), 'references')
    others = [root/name for name in ('values.tp', 'events.dat', 'flows.dat')]
    others.extend(p for p in (root/'pages').rglob('*.tml') if p != path)
    others.extend(p for p in (root/'plugins').glob('*/entry.tp') if p != entry)
    check(all(plugin.encode() not in p.read_bytes() for p in others), 'foreign-reference')


def pages(info, tablet):
    def alias(value):
        return 'display' if value in [p+TITLE+'.tml' for p in ('', '/', '\\')] else page(value)

    devices = info.get('currentPagePathSecondaryDevices')
    check(isinstance(devices, list) and len(devices) == 1 and isinstance(devices[0], dict)
          and devices[0].get('tpDeviceId') == tablet, 'tablet')
    return dict(primary=alias(info.get('currentPagePathMainDevice')),
                secondary=alias(devices[0].get('currentPagePath')))


def observe(tablet):
    with local() as conn:
        channel = Channel(conn)
        info = channel.request_info()
        check_info(info)
        check(channel.receive(.25) is None, 'unstable')
        return pages(info, tablet)


def send_once(channel, step, tablet, before, validate, result, *, both=False):
    check(step in STEPS and before == (BOTH if both else EXPECTED), 'start')
    channel.send(dict(type='pair', id=PLUGIN))
    info = channel.receive(4)
    check(info and info.get('type') == 'info' and info.get('status', 'paired') == 'paired'
          and info.get('pluginId', PLUGIN) == PLUGIN and str(info.get('pluginVersion')) == '1',
          'pair')
    check(pages(info, tablet) == before, 'changed')
    check(validate() == tablet and channel.receive(.4) is None, 'context')
    result['attempted'] = True
    channel.send(dict(type='stateUpdate', id=PHASE, value=STEPS[step]))
    result['sent'] = True
    check(channel.receive(1) is None, 'message')


def run(step, result, *, both=False):
    check(step in ('inspect', *STEPS), 'mode')
    root = installed()
    tablet = guard(root)
    result['before'] = observe(tablet)
    if step == 'inspect':
        return
    expected = BOTH if both else EXPECTED
    check(result['before'] == expected, 'start')
    with socket.create_connection(('127.0.0.1', 12136), timeout=3) as sock:
        send_once(Channel(sock), step, tablet, result['before'], lambda: guard(root), result,
                  both=both)
    result['after'] = observe(tablet)
    check(result['after'] == expected and guard(root) == tablet, 'end')


if __name__ == '__main__':
    result = dict(attempted=False, sent=False)
    try:
        step, both = arguments(sys.argv[1:])
        run(step, result, both=both)
    except Stop as exc:
        result['error'] = str(exc)
    except Exception:
        result['error'] = 'unavailable'
    print(json.dumps(result))
    sys.exit(int('error' in result))
