"""Begrenzte API-10-Seitenbeobachtung mit HG01-Pairing, nur im zugeteilten Gast."""
import json
import os
from pathlib import Path
import re
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / 'display'))
from probe import Channel, Stop, check_info, local
from testseite import TITLE

MAX_SECONDARY = 8
OBSERVE_SECONDS = 30
MISSING = object()
VERSION = re.compile(r'[0-9]{1,9}(?:\.[0-9]{1,6}){0,3}(?: Build [0-9]{1,6})?')
ERRORS = {'no-info', 'partial-frame', 'disconnected', 'oversize', 'message-limit',
          'duplicate-key', 'invalid-packet', 'pair-refused', 'not-installed', 'manifest'}


def metadata(value):
    if value is MISSING:
        return {'type': 'absent', 'presence': 'absent'}
    kind = {type(None): 'null', bool: 'boolean', int: 'number', float: 'number',
            str: 'string', list: 'array', dict: 'object'}[type(value)]
    presence = 'null' if value is None else 'empty' if value in ('', [], {}) else 'present'
    return {'type': kind, 'presence': presence}


def value_at(message, key):
    return message.get(key, MISSING)


def version_field(value):
    result = metadata(value)
    if type(value) in (str, int, float) and VERSION.fullmatch(str(value)):
        result['value'] = value
    else:
        result['value'] = None
    return result


def page_field(value, *, broadcast=False):
    result = metadata(value)
    alias = 'unknown'
    representation = 'unknown'
    if isinstance(value, str) and value:
        alias = 'other'
        representation = 'file-name-or-path' if value.lower().endswith('.tml') else 'text'
        for label, name in (('(main)', 'main'), (TITLE, 'lab')):
            expected = (label,) if broadcast else (label + '.tml', '/' + label + '.tml', '\\' + label + '.tml')
            if value in expected:
                alias = name
                break
    return dict(result, alias=alias, representation=representation)


def usable_id(value):
    if isinstance(value, str) and 0 < len(value) <= 128 and value.strip() == value and value.isprintable():
        return value
    return None


def info_fields(message):
    """Nur bekannte Felder beschreiben. IDs verlassen den lokalen Vergleich nicht."""
    fields = {key: version_field(value_at(message, key))
              for key in ('sdkVersion', 'tpVersionString', 'tpVersionCode', 'pluginVersion')}
    for key in ('status', 'pluginId'):
        fields[key] = metadata(value_at(message, key))
    fields['currentPagePathMainDevice'] = page_field(value_at(message, 'currentPagePathMainDevice'))
    entries = value_at(message, 'currentPagePathSecondaryDevices')
    secondary = dict(metadata(entries), count=None, listStatus='missing', entries=[])
    ids = []
    if isinstance(entries, list):
        secondary['count'] = len(entries)
        if len(entries) <= MAX_SECONDARY and all(isinstance(entry, dict) for entry in entries):
            secondary['listStatus'] = 'reported-list' if entries else 'reported-empty'
            ids = [usable_id(entry.get('tpDeviceId')) for entry in entries]
            for index, (entry, device) in enumerate(zip(entries, ids), 1):
                association = 'unique-id-in-info'
                if device is None:
                    association = 'id-missing-or-invalid'
                elif ids.count(device) != 1:
                    association = 'duplicate-id'
                secondary['entries'].append(dict(
                    role=f'secondary-{index}', association=association,
                    currentPagePath=page_field(value_at(entry, 'currentPagePath')),
                    tpDeviceId=metadata(value_at(entry, 'tpDeviceId')),
                    deviceName=metadata(value_at(entry, 'deviceName'))))
        else:
            secondary['listStatus'] = 'invalid-or-over-limit'
    elif entries is not MISSING and entries is not None:
        secondary['listStatus'] = 'invalid-or-over-limit'
    fields['currentPagePathSecondaryDevices'] = secondary
    return {'source': 'info', 'validity': 'historical-report',
            'mainAssociation': 'id-not-reported-in-info', 'fields': fields}, ids


def change_fields(message, ids):
    device = usable_id(message.get('deviceId'))
    association = {'status': 'missing-or-invalid-id', 'role': None}
    if device is not None:
        count = ids.count(device)
        if count > 1:
            association['status'] = 'duplicate-id'
        elif not count:
            association['status'] = 'no-secondary-match'
        elif None in ids:
            association['status'] = 'incomplete-secondary-ids'
        else:
            association = {'status': 'matched-secondary-id', 'role': f'secondary-{ids.index(device) + 1}'}
    fields = {key: page_field(value_at(message, key), broadcast=True)
              for key in ('previousPageName', 'pageName')}
    fields.update({key: metadata(value_at(message, key)) for key in ('deviceId', 'deviceName', 'deviceIp')})
    return {'source': 'broadcast.pageChange', 'validity': 'historical-report',
            'association': association, 'fields': fields}


def capture(connect, seconds=0, *, on_ready=None):
    """Ein Pair pro Versuch, optional ein begrenztes passives Beobachtungsfenster."""
    report = {'manifestApi': 10, 'infoObservation': None, 'changeObservations': [], 'otherMessages': 0,
              'end': {'connection': 'disconnected', 'currentInfo': None, 'currentChange': None},
              'editor': 'unknown', 'display': 'unknown'}
    outcome = 'local-close'
    channel = None
    start = time.monotonic()
    elapsed = lambda: round((time.monotonic() - start) * 1000)
    try:
        with connect() as sock:
            channel = Channel(sock)
            info = channel.request_info()
            try:
                check_info(info)
            except Stop:
                report['rejectedPairReply'] = {key: metadata(value_at(info, key))
                                               for key in ('type', 'status', 'pluginId', 'pluginVersion')}
                raise
            observation, ids = info_fields(info)
            report['infoObservation'] = dict(observation, receivedMs=elapsed())
            if on_ready is not None:
                on_ready()
            deadline = time.monotonic() + seconds
            while time.monotonic() < deadline:
                message = channel.receive(max(0, deadline - time.monotonic()))
                if message is None:
                    break
                if message.get('type') == 'closePlugin':
                    outcome = 'remote-closePlugin'
                    break
                if message.get('type') == 'info':
                    raise Stop('repeated-info')
                if message.get('type') == 'broadcast' and message.get('event') == 'pageChange':
                    report['changeObservations'].append(dict(change_fields(message, ids), receivedMs=elapsed()))
                else:
                    report['otherMessages'] += 1
    except Stop as exc:
        code = str(exc)
        if code == 'disconnected' and channel is not None and channel.pending:
            report['error'], outcome = 'partial-frame', 'aborted'
        elif code == 'disconnected' and report['infoObservation'] is not None:
            outcome = 'remote-eof'
        else:
            report['error'] = code if code in ERRORS or code == 'repeated-info' else 'unavailable'
            outcome = 'aborted'
    except (UnicodeError, json.JSONDecodeError):
        report['error'], outcome = 'invalid-packet', 'aborted'
    except Exception:
        report['error'], outcome = 'unavailable', 'aborted'
    report.update(valid='error' not in report, elapsedMs=elapsed())
    report['end']['reason'] = outcome
    return report


def guest_confirmed(env):
    expected = env.get('FX_W03_VM02_COMPUTERNAME')
    actual = env.get('COMPUTERNAME')
    return bool(expected and actual and expected.casefold() == actual.casefold())


def compact(report):
    return json.dumps(report, ensure_ascii=True, separators=(',', ':'))


def focus_capture():
    sys.path.insert(0, str(HERE.parents[1]))
    from fokus import measure, reader
    time.sleep(10)
    cmd = [sys.executable, '-B', str(Path(__file__).resolve()), '--vm02-info']
    stats, code, output = measure(reader(), cmd, 15, 4)
    observation = json.loads(output)
    stable = stats['stable'] and all(phase['samples'] >= 2 for phase in stats['phases'].values())
    return {'source': 'desktop-focus', 'valid': bool(code == 0 and observation['valid'] and stable),
            'windows': stats, 'observation': observation}


def main(args):
    if args not in (['--vm02-info'], ['--vm02-observe'], ['--vm02-focus']):
        return {'valid': False, 'error': 'invalid-input'}
    if not guest_confirmed(os.environ):
        return {'valid': False, 'error': 'guest-not-confirmed'}
    if args == ['--vm02-focus']:
        try:
            return focus_capture()
        except Exception:
            return {'valid': False, 'error': 'focus-unavailable'}
    if args == ['--vm02-observe']:
        def ready():
            print('W03: info angenommen, Beobachtung läuft.', file=sys.stderr, flush=True)
        return dict(capture(local, OBSERVE_SECONDS, on_ready=ready), source='desktop-api')
    return dict(capture(local), source='desktop-api')


if __name__ == '__main__':
    result = main(sys.argv[1:])
    print(compact(result))
    sys.exit(0 if result['valid'] else 1)
