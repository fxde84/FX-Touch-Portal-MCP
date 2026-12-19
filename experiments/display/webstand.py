"""HG09 · Getrennte Leseproben für Seiten und Startinhalt ohne URL-Ausgabe."""
import json
import sys

from getrennt import pages
from measure import HERE, measure, reader
from ansichten import SHORT, uri
from probe import Channel, Stop, check, check_info, installed, local, tablet_id, unique
from webprobe import TITLE


def stored(root):
    path = root/'pages'/(TITLE+'.tml')
    check(path.resolve() == path and path.is_file() and path.stat().st_size <= 256000, 'file')
    obj = json.loads(path.read_text('utf-8-sig'), object_pairs_hook=unique)
    check(obj.get('KEY_TITLE') == TITLE, 'page')
    field = obj['BUTTONS'][0][0]
    check(field.get('kCT') == 6 and field.get('COLS') == 2, 'not-webview')
    value = field.get('kWvU')
    if value == SHORT:
        return dict(start='short')
    if value == uri('base'):
        return dict(start='base')
    return dict(start='other')


def snapshot(info, tablet):
    check_info(info)
    result = pages(info, tablet)
    for role, value in (
        ('primary',info.get('currentPagePathMainDevice')),
        ('secondary',info['currentPagePathSecondaryDevices'][0].get('currentPagePath')),
    ):
        if value in [p+TITLE+'.tml' for p in ('', '/', '\\')]:
            result[role] = 'web'
    return result


def inspect():
    tablet = tablet_id(installed())
    with local() as conn:
        channel = Channel(conn)
        info = channel.request_info()
        check(channel.receive(.25) is None, 'unstable')
        return snapshot(info, tablet)


if __name__ == '__main__':
    try:
        if sys.argv[1:] == ['stored']:
            print(json.dumps(stored(installed())))
        elif sys.argv[1:] == ['--read']:
            print(json.dumps(inspect()))
        elif sys.argv[1:] == ['inspect']:
            cmd = [sys.executable, '-B', str(HERE/'webstand.py'), '--read']
            windows, code, output = measure(reader(), cmd, 15, .75)
            print(json.dumps(dict(profile='HG09', step='inspect', windows=windows,
                                  result=json.loads(output) if output else None)))
            sys.exit(code or int(not windows['stable']))
        else:
            raise SystemExit(2)
    except Stop as exc:
        print(json.dumps(dict(error=str(exc))))
        sys.exit(1)
    except Exception:
        print('{"error":"unavailable"}')
        sys.exit(1)
