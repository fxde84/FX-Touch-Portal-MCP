"""HG01/HG02. Feste lokale Abfragen, kein Editorzugriff, keine Geräte-IDs in Ausgaben."""
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import select
import socket
import time

from paket import ID, PHONE_ID, manifest

LAB = 'FX Sichtprobe r001'
PAGES = {'(main)': 'main', LAB: 'lab'}
EVENTS = {key: f'{ID}.tablet.{key}' for key in ('main', 'lab')}
PHONE_EVENTS = {key: f'{PHONE_ID}.phone.{key}' for key in EVENTS}


class Stop(Exception):
    """Nur feste Fehlercodes ausgeben."""


def check(ok, code):
    if not ok:
        raise Stop(code)


def unique(items):
    obj = dict(items)
    check(len(obj) == len(items), 'duplicate-key')
    return obj


def page(value, *, broadcast=False):
    if not isinstance(value, str) or not value:
        return 'unknown'
    if broadcast and value in PAGES:
        return PAGES[value]
    for label, alias in PAGES.items():
        if value in (label+'.tml', '/'+label+'.tml', '\\'+label+'.tml'):
            return alias
    return 'other'


@dataclass(frozen=True)
class Pair:
    primary: str
    secondary: str
    device: str = field(repr=False)

    def public(self):
        return dict(primary=self.primary, secondary=self.secondary)


def check_info(info, phone=False):
    plugin = PHONE_ID if phone else ID
    check(info.get('type') == 'info' and info.get('status', 'paired') == 'paired'
          and info.get('pluginId', plugin) == plugin and str(info.get('pluginVersion')) == '1',
          'pair-refused')


def snapshot(info, phone=False):
    check_info(info, phone)
    devices = info.get('currentPagePathSecondaryDevices')
    check(isinstance(devices, list) and len(devices) == 1 and isinstance(devices[0], dict),
          'secondary-count')
    secondary = devices[0]
    device = secondary.get('tpDeviceId')
    check(isinstance(device, str) and 0 < len(device) <= 128 and device.strip() == device
          and device.isprintable(), 'secondary-id')
    return Pair(page(info.get('currentPagePathMainDevice')),
                page(secondary.get('currentPagePath')), device)


class Channel:
    def __init__(self, sock):
        self.sock = sock
        self.pending = b''
        self.count = 0

    def send(self, message):
        self.sock.settimeout(2)
        self.sock.sendall((json.dumps(message)+'\n').encode())

    def receive(self, seconds):
        deadline = time.monotonic() + seconds
        while b'\n' not in self.pending:
            left = deadline - time.monotonic()
            if left <= 0 or not select.select([self.sock], [], [], left)[0]:
                check(not self.pending, 'partial-frame')
                return None
            data = self.sock.recv(4096)
            check(data, 'disconnected')
            self.pending += data
            check(len(self.pending.split(b'\n', 1)[0]) <= 16384, 'oversize')
        line, self.pending = self.pending.split(b'\n', 1)
        self.count += 1
        check(self.count <= 16, 'message-limit')
        obj = json.loads(line.decode('utf-8'), object_pairs_hook=unique)
        check(isinstance(obj, dict), 'invalid-packet')
        return obj

    def request_info(self, phone=False):
        self.send({'type': 'pair', 'id': PHONE_ID if phone else ID})
        info = self.receive(4)
        check(info is not None, 'no-info')
        return info

    def pair(self, phone=False):
        return snapshot(self.request_info(phone), phone)


def connections(connect, expected_tablet):
    """Reine Diagnose bei getrennter Verbindung. Kein Pair für navigate erzeugen."""
    with connect() as sock:
        channel = Channel(sock)
        info = channel.request_info()
        check_info(info)
        check(channel.receive(.25) is None, 'context-change')
    devices = info.get('currentPagePathSecondaryDevices')
    count = len(devices) if isinstance(devices, list) else None
    result = dict(primary=page(info.get('currentPagePathMainDevice')),
                  secondaryCount=count, secondary='unknown', secondaryMatchesA1=None)
    if count == 1:
        pair = snapshot(info)
        result.update(secondary=pair.secondary, secondaryMatchesA1=pair.device == expected_tablet)
    return result


def read(connect, phone=False):
    with connect() as sock:
        channel = Channel(sock)
        pair = channel.pair(phone)
        check(channel.receive(.25) is None, 'context-change')
        return pair


def navigate(connect, expected, target, binding_ok, result, *, primary_matches=None,
             quiet=.6, timeout=5):
    """Ein Ereignis. Erfolg benötigt zusätzlich eine neue unabhängige Kopplungsantwort."""
    check(target in EVENTS, 'route')
    phone = primary_matches is not None
    if phone:
        check(expected.secondary == 'lab' and not primary_matches(expected.device), 'tablet')
        source = expected.primary
        end = Pair(target, 'lab', expected.device)
    else:
        check(expected.primary == 'main', 'start')
        source = expected.secondary
        end = Pair('main', target, expected.device)
    check(source in EVENTS and source != target, 'start')
    with connect() as sock:
        channel = Channel(sock)
        before = channel.pair(phone)
        check(before == expected, 'different-start')
        check(channel.receive(quiet) is None, 'context-change')
        check(binding_ok(before.device), 'binding')
        result['attempted'] = True
        events = PHONE_EVENTS if phone else EVENTS
        channel.send(dict(type='triggerEvent', eventId=events[target], states={}))
        msg = channel.receive(timeout)
        check(msg is not None, 'no-broadcast')
        check(msg.get('type') == 'broadcast' and msg.get('event') == 'pageChange',
              'unexpected-message')
        # Auch eine unvollständige Meldung ohne Rohdaten auswertbar machen.
        change = dict(hasDevice=bool(msg.get('deviceId')),
                      matchesSecondary=msg.get('deviceId') == before.device,
                      source=page(msg.get('previousPageName'), broadcast=True),
                      target=page(msg.get('pageName'), broadcast=True))
        result['pageChange'] = change
        if phone:
            change['matchesPrimary'] = primary_matches(msg.get('deviceId'))
            check(change['matchesPrimary'] and not change['matchesSecondary'], 'unassigned')
        else:
            check(change['matchesSecondary'], 'unassigned')
        check(change['target'] == target, 'wrong-target')
        check(change['source'] == source, 'wrong-source')
        result['broadcast'] = True
        check(channel.receive(quiet) is None, 'additional-message')
    after = read(connect, phone)
    result['after'] = after.public()
    check(after == end, 'different-end')
    check(binding_ok(after.device), 'binding-changed')


def installed(phone=False):
    root = Path(os.environ['APPDATA'])/'TouchPortal'
    file = root/'plugins'/('fxhgphone' if phone else 'fxhg')/'entry.tp'
    check(file.is_file() and file.stat().st_size <= 8192, 'not-installed')
    check(json.loads(file.read_text('utf-8-sig'), object_pairs_hook=unique) == manifest(phone),
          'manifest')
    return root


def local(phone=False):
    installed(phone)
    return socket.create_connection(('127.0.0.1', 12136), timeout=3)


def tablet_id(root):
    # Nur die lokale A1-Zuordnung lesen, keine Übernahme aus freien Eingaben.
    path = root/'pages'/(LAB+'.tml')
    data = json.loads(path.read_text('utf-8-sig'), object_pairs_hook=unique)
    button = data['BUTTONS'][1][0]
    check(data['KEY_TITLE'] == LAB and button['T'] == 'A1' and len(button['A']) == 4,
          'lab-button')
    action = button['A'][3]
    check(action.get('KEY_TYPE') == 'GOTO_PAGE_ON_DEVICE_ACTION' and
          action.get('kIEn') is True and action.get('kPP') == '\\(main).tml', 'lab-route')
    return action['kDI']


def inspect():
    pair = read(local)
    return dict(pages=pair.public(), secondaryMatchesA1=pair.device == tablet_id(installed()))


if __name__ == '__main__':
    import sys
    try:
        check(sys.argv[1:] in (['--read'], ['--connections']), 'read-only')
        print(json.dumps(inspect() if sys.argv[1] == '--read'
                         else connections(local, tablet_id(installed()))))
    except Stop as exc:
        print(json.dumps({'error': str(exc)}))
        sys.exit(1)
    except Exception:
        print('{"error":"unavailable"}')
        sys.exit(1)
