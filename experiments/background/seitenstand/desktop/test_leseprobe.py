"""Synthetische Gegenstelle und Archivprüfung, ohne Desktop- oder Gerätezugriff."""
from contextlib import contextmanager
from io import BytesIO
import json
import socket
import sys
from threading import Thread
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from leseprobe import Channel, HERE, capture, compact, guest_confirmed, main, focus_capture
from probe import ID
from testseite import TITLE, TARGET, layout
from werkbank import archive
from paket import manifest

FIRST = 'synthetic-id-alpha'
SECOND = 'synthetic-id-beta'
PATH = '\\' + TITLE + '.tml'


def info(**overrides):
    message = dict(type='info', pluginVersion=1, sdkVersion='13', tpVersionString='4.7 Build 2',
                   currentPagePathMainDevice='\\(main).tml', currentPagePathSecondaryDevices=[
                       dict(tpDeviceId=FIRST, currentPagePath=PATH, deviceName='synthetic-private-name'),
                       dict(tpDeviceId=SECOND, currentPagePath=PATH)])
    return dict(message, **overrides)


def change(**overrides):
    return dict(dict(type='broadcast', event='pageChange', previousPageName=TITLE,
                     pageName='(main)', deviceId=FIRST, deviceIp='192.0.2.1'), **overrides)


class Peer:
    def __init__(self, frames, *, eof=False):
        self.frames = frames
        self.eof = eof
        self.wire = []
        self.trailing = None

    @contextmanager
    def connect(self):
        client, peer = socket.socketpair()

        def serve():
            with peer:
                try:
                    channel = Channel(peer)
                    self.wire.append(channel.receive(1))
                    for message in self.frames:
                        if isinstance(message, bytes):
                            peer.sendall(message)
                        else:
                            channel.send(message)
                    if not self.eof:
                        peer.settimeout(2)
                        self.trailing = peer.recv(4096)
                except OSError:
                    pass

        thread = Thread(target=serve)
        thread.start()
        try:
            with client:
                yield client
        finally:
            thread.join(3)
            if thread.is_alive():
                raise RuntimeError('synthetic-peer-timeout')


class ReaderTests(unittest.TestCase):
    def observed(self, frames, seconds=.05, **options):
        peer = Peer(frames, **options)
        report = capture(peer.connect, seconds)
        self.assertEqual(peer.wire, [dict(type='pair', id=ID)])
        self.assertIn(peer.trailing, (b'', None))
        self.assertNotRegex(compact(report), r'synthetic-id-|synthetic-private-name|192\.0\.2\.1|ignored-secret')
        self.assertEqual(report['end']['connection'], 'disconnected')
        self.assertIsNone(report['end']['currentInfo'])
        self.assertIsNone(report['end']['currentChange'])
        self.assertEqual((report['editor'], report['display']), ('unknown', 'unknown'))
        return report

    def test_startup(self):
        report = self.observed([info(currentPagePathMainDevice='', currentPagePathSecondaryDevices=[])], seconds=0)
        self.assertTrue(report['valid'])
        self.assertEqual(report['end']['reason'], 'local-close')
        fields = report['infoObservation']['fields']
        self.assertEqual(fields['sdkVersion'], dict(type='string', presence='present', value='13'))
        self.assertEqual(fields['tpVersionString']['value'], '4.7 Build 2')
        self.assertEqual(fields['tpVersionCode'], dict(type='absent', presence='absent', value=None))
        self.assertEqual(fields['currentPagePathMainDevice'], dict(type='string', presence='empty',
                                                                  alias='unknown', representation='unknown'))
        self.assertEqual(fields['currentPagePathSecondaryDevices'], dict(type='array', presence='empty', count=0,
                                                                       listStatus='reported-empty', entries=[]))
        self.assertEqual(report['infoObservation']['mainAssociation'], 'id-not-reported-in-info')

    def test_missing_and_invalid_fields(self):
        for value, expected, status in ((None, 'null', 'missing'), ({}, 'object', 'invalid-or-over-limit'),
                                        ('', 'string', 'invalid-or-over-limit')):
            report = self.observed([dict(type='info', pluginVersion='1', currentPagePathSecondaryDevices=value)], 0)
            fields = report['infoObservation']['fields']
            self.assertEqual(fields['currentPagePathMainDevice']['type'], 'absent')
            self.assertEqual(fields['currentPagePathSecondaryDevices']['type'], expected)
            self.assertEqual(fields['currentPagePathSecondaryDevices']['listStatus'], status)
        report = self.observed([dict(type='info', pluginVersion=1, sdkVersion=13)], 0)
        self.assertEqual(report['infoObservation']['fields']['sdkVersion']['type'], 'number')
        self.assertEqual(report['infoObservation']['fields']['currentPagePathSecondaryDevices']['type'], 'absent')

    def test_change_and_unassigned(self):
        unassigned = change(pageName=TITLE)
        del unassigned['deviceId']
        report = self.observed([info(), change(), {'type': 'action', 'secret': 'ignored-secret'}, unassigned])
        self.assertTrue(report['valid'])
        self.assertEqual(report['otherMessages'], 1)
        fields = report['infoObservation']['fields']
        self.assertEqual(fields['currentPagePathMainDevice']['alias'], 'main')
        self.assertEqual([x['currentPagePath']['alias'] for x in fields['currentPagePathSecondaryDevices']['entries']],
                         ['lab', 'lab'])
        assigned, missing = report['changeObservations']
        self.assertEqual(assigned['association'], dict(status='matched-secondary-id', role='secondary-1'))
        self.assertEqual(assigned['fields']['pageName']['alias'], 'main')
        self.assertEqual(assigned['fields']['pageName']['representation'], 'text')
        self.assertEqual(assigned['fields']['previousPageName']['alias'], 'lab')
        self.assertEqual(missing['association'], dict(status='missing-or-invalid-id', role=None))
        self.assertEqual(missing['fields']['deviceId']['type'], 'absent')
        self.assertLessEqual(assigned['receivedMs'], missing['receivedMs'])

    def test_association_ambiguities(self):
        for entries, expected in (
            ([], 'no-secondary-match'),
            ([dict(tpDeviceId=FIRST), dict(tpDeviceId=FIRST)], 'duplicate-id'),
            ([dict(tpDeviceId=FIRST), {}], 'incomplete-secondary-ids'),
            ([dict(tpDeviceId=SECOND)], 'no-secondary-match'),
            ([dict(tpDeviceId=FIRST), None], 'no-secondary-match'),
            ([dict(tpDeviceId=FIRST)] * 9, 'no-secondary-match'),
        ):
            report = self.observed([info(currentPagePathSecondaryDevices=entries), change()])
            self.assertEqual(report['changeObservations'][0]['association'], dict(status=expected, role=None))

    def test_unknown_values_are_not_returned(self):
        report = self.observed([info(currentPagePathMainDevice='C:\\ignored-secret.tml',
                                     tpVersionString='ignored-secret'),
                                change(previousPageName=12, pageName='ignored-secret')])
        fields = report['infoObservation']['fields']
        self.assertEqual(fields['currentPagePathMainDevice']['alias'], 'other')
        self.assertIsNone(fields['tpVersionString']['value'])
        fields = report['changeObservations'][0]['fields']
        self.assertEqual(fields['previousPageName']['type'], 'number')
        self.assertEqual(fields['pageName']['alias'], 'other')

    def test_termination_and_independent_connections(self):
        for frames, eof, reason in (([info(), change(), {'type': 'closePlugin'}], False, 'remote-closePlugin'),
                                    ([info(), change()], True, 'remote-eof')):
            report = self.observed(frames, eof=eof)
            self.assertTrue(report['valid'])
            self.assertEqual(report['end']['reason'], reason)
            self.assertEqual(len(report['changeObservations']), 1)
            next_report = self.observed([info(currentPagePathMainDevice='', currentPagePathSecondaryDevices=[])], 0)
            self.assertEqual(next_report['changeObservations'], [])
            self.assertEqual(next_report['infoObservation']['fields']['currentPagePathMainDevice']['alias'], 'unknown')

    def test_malformed_and_repeated_packets(self):
        for frames, error, eof in (
            ([{'type': 'info', 'pluginVersion': 2}], 'pair-refused', False),
            ([{'type': 'info'}], 'pair-refused', False),
            ([b'{"type":'], 'partial-frame', True),
            ([info(), info()], 'repeated-info', False),
            ([info(), b'{"type":"broadcast","type":"info"}\n'], 'duplicate-key', False),
            ([info(), b'{broken}\n'], 'invalid-packet', False),
            ([info(), b'{"type":'], 'partial-frame', True),
            ([info(), b'x' * 17000 + b'\n'], 'oversize', False),
            ([info()] + [change()] * 16, 'message-limit', False),
        ):
            report = self.observed(frames, .1, eof=eof)
            self.assertFalse(report['valid'])
            self.assertEqual(report['error'], error)
            self.assertEqual(report['end']['reason'], 'aborted')

    def test_fragmented_frame(self):
        packet = (json.dumps(info(), ensure_ascii=False) + '\n').encode('utf-8')
        report = self.observed([packet[:11], packet[11:]], 0)
        self.assertTrue(report['valid'])

    def test_ready_only_after_accepted_info(self):
        notices = []
        peer = Peer([info()])
        report = capture(peer.connect, .05, on_ready=lambda: notices.append('ready'))
        self.assertTrue(report['valid'])
        self.assertEqual(notices, ['ready'])
        peer = Peer([dict(type='info')])
        report = capture(peer.connect, .05, on_ready=lambda: notices.append('rejected'))
        self.assertFalse(report['valid'])
        self.assertEqual(notices, ['ready'])

    def test_info_output_fits_existing_focus_reader(self):
        devices = [dict(tpDeviceId=FIRST, currentPagePath=PATH, deviceName='x') for _ in range(8)]
        report = self.observed([info(currentPagePathSecondaryDevices=devices)], 0)
        self.assertLess(len(compact(dict(report, source='desktop-api')).encode('utf-8')) + 1, 4096)

    def test_guard_and_focus_wrapper(self):
        self.assertFalse(guest_confirmed({}))
        self.assertFalse(guest_confirmed(dict(FX_W03_VM02_COMPUTERNAME='guest', COMPUTERNAME='other')))
        self.assertTrue(guest_confirmed(dict(FX_W03_VM02_COMPUTERNAME='guest', COMPUTERNAME='GUEST')))
        with patch.dict('os.environ', {}, clear=True):
            self.assertEqual(main(['--vm02-info']), dict(valid=False, error='guest-not-confirmed'))
        self.assertEqual(main(['--vm02-info', 'other']), dict(valid=False, error='invalid-input'))
        sys.path.insert(0, str(HERE.parents[1]))
        stats = dict(stable=True, phases={phase: dict(samples=2) for phase in ('before', 'during', 'after')})
        with patch('fokus.reader', return_value=object()), patch('leseprobe.time.sleep'), \
                patch('fokus.measure', return_value=(stats, 0, b'{"valid":true}')) as measure:
            self.assertTrue(focus_capture()['valid'])
            self.assertEqual(measure.call_args.args[1][-1], '--vm02-info')
            self.assertEqual(measure.call_args.args[3], 4)
        stats['phases']['during']['samples'] = 1
        with patch('fokus.reader'), patch('leseprobe.time.sleep'), \
                patch('fokus.measure', return_value=(stats, 0, b'{"valid":true}')):
            self.assertFalse(focus_capture()['valid'])

    def test_test_page_and_pairing_profile(self):
        with ZipFile(BytesIO(archive(layout()))) as package:
            self.assertIsNone(package.testzip())
            self.assertEqual(package.namelist(), ['version.json', 'data.json'])
            data = json.loads(package.read('data.json'))
        self.assertEqual((data['values'], data['flows']), ([], []))
        self.assertEqual(len(data['pages']), 1)
        page = json.loads(data['pages'][0])
        self.assertEqual((page['KEY_TITLE'], page['KEY_ROWS'], page['KEY_COLUMNS']), (TITLE, 2, 4))
        tiles = [tile for row in page['BUTTONS'] for tile in row if tile]
        self.assertEqual(len(tiles), 2)
        self.assertTrue(all(not tile['E'] and not tile['C'] for tile in tiles))
        self.assertEqual(tiles[0]['A'], [])
        self.assertEqual((tiles[1]['T'], tiles[1]['A']), ('Zurück zu Main', [TARGET]))
        self.assertEqual(manifest()['api'], 10)
        self.assertNotIn('plugin_start_cmd', manifest())


if __name__ == '__main__':
    unittest.main()
