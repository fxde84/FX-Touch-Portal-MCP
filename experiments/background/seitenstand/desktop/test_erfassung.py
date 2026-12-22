"""Künstliche Transport- und Zeitproben für W03b, ohne Touch-Portal-Zugriff."""

from contextlib import contextmanager, redirect_stdout, redirect_stderr
from io import StringIO
import json
import socket
from threading import Event, Thread
import unittest
from unittest.mock import patch

from erfassung import capture
from probe import Channel, ID
from test_leseprobe import Peer


SECRET = 'SYNTHETIC-PRIVATE-MARKER'
PRIMARY = SECRET + '-primary'
SECONDARY = SECRET + '-secondary'
LAB = '\\FX W03 Seitenprobe.tml'
MAIN = '\\(main).tml'
MS = 1_000_000


def info(path, **overrides):
    result = {'type': 'info', 'status': 'paired', 'pluginVersion': 1,
              'currentPagePathMainDevice': path, 'currentPagePathSecondaryDevices': [],
              'unused': SECRET + '-info'}
    return dict(result, **overrides)


def change(**overrides):
    result = {'type': 'broadcast', 'event': 'pageChange', 'previousPageName': LAB,
              'pageName': MAIN, 'deviceId': PRIMARY, 'deviceName': SECRET + '-name',
              'deviceIp': SECRET + '-address'}
    return dict(result, **overrides)


def secondary(device=SECONDARY, path=SECRET + '-path'):
    return {'tpDeviceId': device, 'currentPagePath': path, 'deviceName': SECRET + '-name'}


def wire(message):
    return (json.dumps(message) + '\n').encode('utf-8')


class Clock:
    def __init__(self, early_timeout_ns=0):
        self.ns = 0
        self.early_timeout_ns = early_timeout_ns

    def read(self):
        return self.ns

    def seconds(self):
        return self.ns / 1_000_000_000

    def select(self, readers, writers, errors, seconds):
        sock, = readers
        deadline = self.ns + round(seconds * 1_000_000_000)
        if sock.frames and sock.frames[0][0] <= deadline:
            self.ns = max(self.ns, sock.frames[0][0])
            return readers, [], []
        if self.early_timeout_ns:
            self.ns = max(self.ns, deadline - self.early_timeout_ns)
            self.early_timeout_ns = 0
            return [], [], []
        self.ns = deadline + sock.overshoot_ns
        return [], [], []


class SyntheticSocket:
    def __init__(self, clock, frames, trace, number, overshoot_ns):
        self.frames = [(clock.ns + at * MS, value if isinstance(value, bytes) else wire(value))
                       for at, value in frames]
        self.trace, self.number = trace, number
        self.overshoot_ns = overshoot_ns
        self.closed = False
        self.sent = []

    def settimeout(self, _):
        if self.closed:
            raise OSError('closed')

    def sendall(self, data):
        self.sent.append(json.loads(data))
        self.trace.append(('pair', self.number))

    def recv(self, limit):
        if self.closed:
            raise OSError('closed')
        due, data = self.frames[0]
        chunk, rest = data[:limit], data[limit:]
        if rest:
            self.frames[0] = (due, rest)
        else:
            self.frames.pop(0)
        return chunk

    def close(self):
        if not self.closed:
            self.closed = True
            self.trace.append(('close', self.number))


class Connections:
    def __init__(self, clock, scripts, *, overshoot_ns=0, fail_exit=False, reuse=False):
        self.clock, self.scripts = clock, scripts
        self.overshoot_ns, self.fail_exit, self.reuse = overshoot_ns, fail_exit, reuse
        self.sockets, self.trace = [], []
        self.active = None
        self.overlaps = 0

    @contextmanager
    def connect(self):
        if self.active is not None:
            self.overlaps += 1
            raise AssertionError('overlapping connections')
        number = len(self.sockets) + 1
        if self.reuse and self.sockets:
            sock = self.sockets[0]
            sock.closed = False
        else:
            sock = SyntheticSocket(self.clock, self.scripts[number - 1], self.trace, number,
                                   self.overshoot_ns if number == 1 else 0)
        self.sockets.append(sock)
        self.active = sock
        self.trace.append(('open', number))
        try:
            yield sock
        finally:
            sock.close()
            self.trace.append(('exit', number))
            self.active = None
            if self.fail_exit and number == 1:
                raise OSError(SECRET)


class CaptureTests(unittest.TestCase):
    def observed(self, first=None, second=None, *, duration=30, reference=PRIMARY,
                 overshoot_ns=0, early_timeout_ns=0, fail_exit=False, reuse=False, ready_error=False):
        if first is None:
            first = [(11, info(LAB)), (15, change())]
        if second is None:
            second = [(17, info(MAIN))]
        clock = Clock(early_timeout_ns)
        connections = Connections(clock, [first, second], overshoot_ns=overshoot_ns,
                                  fail_exit=fail_exit, reuse=reuse)

        def ready():
            connections.trace.append(('ready', None))
            if ready_error:
                raise RuntimeError(SECRET)

        stdout, stderr = StringIO(), StringIO()
        with patch('probe.time.monotonic', clock.seconds), patch('probe.select.select', clock.select), \
                redirect_stdout(stdout), redirect_stderr(stderr):
            options = {} if duration is None else {'observation_ms': duration}
            result = capture(connections.connect, primary_reference=reference, on_ready=ready,
                             clock_ns=clock.read, **options)
        self.assertEqual(stdout.getvalue() + stderr.getvalue(), '')
        self.assertNotIn(SECRET, json.dumps(result))
        self.assertNotIn(ID, json.dumps(result))
        self.assertNotIn(json.dumps(LAB)[1:-1], json.dumps(result))
        self.assertNotIn(json.dumps(MAIN)[1:-1], json.dumps(result))
        self.assertIsNone(connections.active)
        self.assertEqual(connections.overlaps, 0)
        self.assertTrue(all(sock.closed for sock in connections.sockets))
        for sock in connections.sockets:
            self.assertEqual(sock.sent, [{'type': 'pair', 'id': ID}])
        return result, connections

    def test_independent_connections_and_timing(self):
        result, connections = self.observed()
        self.assertTrue(result['comparison']['confirmed'])
        self.assertEqual(result['transport']['before'], {'connection': 'closed', 'connectionError': None,
                         'pairError': None, 'pairMs': 11, 'frameCount': 2})
        self.assertEqual(result['transport']['after'], {'connection': 'closed', 'connectionError': None,
                         'pairError': None, 'pairMs': 17, 'frameCount': 1})
        self.assertEqual(result['transport']['window'], {'elapsedMs': 30, 'completed': True, 'error': None})
        self.assertEqual(connections.trace, [('open', 1), ('pair', 1), ('ready', None),
                         ('close', 1), ('exit', 1), ('open', 2), ('pair', 2), ('close', 2), ('exit', 2)])
        self.assertIsNot(connections.sockets[0], connections.sockets[1])

    def test_fixture_detects_overlap(self):
        fixture = Connections(Clock(), [[], []])
        with fixture.connect():
            with self.assertRaises(AssertionError):
                with fixture.connect():
                    self.fail('second must not overlap')
        self.assertEqual(fixture.overlaps, 1)

    def test_explicitly_reused_connection_is_rejected(self):
        result, connections = self.observed(reuse=True)
        self.assertFalse(result['comparison']['confirmed'])
        self.assertEqual(result['transport']['after']['pairError'], 'connection-reused')
        self.assertEqual(len(connections.sockets[0].sent), 1)

    def test_first_close_failure_prevents_second_connection(self):
        result, connections = self.observed(fail_exit=True)
        self.assertFalse(result['comparison']['confirmed'])
        self.assertEqual(result['transport']['before']['connectionError'], 'close-failed')
        self.assertEqual(result['transport']['after']['connection'], 'not-attempted')
        self.assertEqual(len(connections.sockets), 1)

    def test_plugin_id_and_version_checked_on_both_connections(self):
        result, _ = self.observed([(1, info(LAB, pluginVersion='1', pluginId=ID)), (3, change())],
                                  [(2, info(MAIN, pluginId=ID))])
        self.assertTrue(result['comparison']['confirmed'])
        for field in ({'pluginId': SECRET}, {'pluginVersion': 2}, {'pluginVersion': True},
                      {'status': 'refused'}, {'type': 'broadcast'}):
            with self.subTest(field=tuple(field)):
                result, connections = self.observed([(1, info(LAB, **field))])
                self.assertEqual(result['transport']['before']['pairError'], 'pair-refused')
                self.assertFalse(result['comparison']['confirmed'])
                self.assertNotIn(('ready', None), connections.trace)
                self.assertEqual(len(connections.sockets), 1)
                result, connections = self.observed(second=[(1, info(MAIN, **field))])
                self.assertEqual(result['transport']['after']['pairError'], 'pair-refused')
                self.assertFalse(result['comparison']['confirmed'])
                self.assertEqual(len(connections.sockets), 2)

    def test_missing_pre_info_without_ready_or_post(self):
        result, connections = self.observed([])
        self.assertEqual(result['transport']['before']['pairError'], 'no-info')
        self.assertEqual(result['transport']['before']['pairMs'], 4000)
        self.assertEqual(result['transport']['window']['elapsedMs'], None)
        self.assertFalse(result['comparison']['confirmed'])
        self.assertEqual(len(connections.sockets), 1)
        self.assertNotIn(('ready', None), connections.trace)

    def test_repeated_info_cannot_be_followup(self):
        result, connections = self.observed([(1, info(LAB)), (2, change()), (3, info(MAIN))], [])
        self.assertEqual(result['transport']['window']['error'], 'repeated-info')
        self.assertEqual(result['transport']['after']['pairError'], 'no-info')
        self.assertEqual(result['comparison']['after']['status'], 'missing')
        self.assertFalse(result['comparison']['confirmed'])
        self.assertEqual(len(connections.sockets), 2)

    def test_missing_followup(self):
        result, _ = self.observed(second=[])
        self.assertEqual(result['transport']['after']['pairError'], 'no-info')
        self.assertEqual(result['transport']['after']['pairMs'], 4000)
        self.assertFalse(result['comparison']['confirmed'])

    def test_transport_timeout_during_pairing(self):
        send = SyntheticSocket.sendall

        for number in (1, 2):
            def timed_out(sock, data):
                send(sock, data)
                if sock.number == number:
                    raise TimeoutError(SECRET)

            with patch.object(SyntheticSocket, 'sendall', timed_out):
                result, connections = self.observed()
            self.assertFalse(result['comparison']['confirmed'])
            stage = 'before' if number == 1 else 'after'
            self.assertEqual(result['transport'][stage]['pairError'], 'transport-timeout')
            self.assertEqual(len(connections.sockets), number)

    def test_message_buffered_before_readiness_cannot_confirm(self):
        result, _ = self.observed([(1, wire(info(LAB)) + wire(change()))])
        self.assertEqual(result['transport']['window']['elapsedMs'], 30)
        self.assertEqual(result['transport']['window']['error'], 'pre-window-data')
        self.assertEqual(result['comparison']['observation']['changeCount'], 1)
        self.assertFalse(result['comparison']['confirmed'])

    def test_window_does_not_finish_after_first_change(self):
        result, _ = self.observed([(1, info(LAB)), (2, change()), (29, change())])
        self.assertEqual(result['transport']['window']['elapsedMs'], 30)
        self.assertEqual(result['comparison']['observation']['changeCount'], 2)
        self.assertIn('multiple-changes', result['comparison']['reasons'])
        self.assertFalse(result['comparison']['confirmed'])

    def test_all_frames_already_received_at_deadline_are_counted(self):
        result, _ = self.observed([(1, info(LAB)), (31, wire(change()) + wire(change()))])
        self.assertEqual(result['transport']['window']['elapsedMs'], 30)
        self.assertTrue(result['transport']['window']['completed'])
        self.assertEqual(result['comparison']['observation']['changeCount'], 2)
        self.assertFalse(result['comparison']['confirmed'])

    def test_no_change(self):
        result, _ = self.observed([(1, info(LAB))])
        self.assertTrue(result['transport']['window']['completed'])
        self.assertIn('missing-change', result['comparison']['reasons'])
        self.assertFalse(result['comparison']['confirmed'])

    def test_additional_messages_remain_visible_to_comparison(self):
        result, _ = self.observed([(1, info(LAB)), (2, change()), (29, {'type': 'action', 'secret': SECRET})])
        self.assertTrue(result['transport']['window']['completed'])
        self.assertEqual(result['comparison']['observation']['unexpectedCount'], 1)
        self.assertFalse(result['comparison']['confirmed'])

    def test_remote_close_and_eof(self):
        for frame, error in (({'type': 'closePlugin'}, 'remote-closePlugin'), (b'', 'disconnected')):
            with self.subTest(error=error):
                result, connections = self.observed([(1, info(LAB)), (2, change()), (3, frame)])
                self.assertEqual(result['transport']['window']['error'], error)
                self.assertFalse(result['transport']['window']['completed'])
                self.assertEqual(result['transport']['after']['connection'], 'closed')
                self.assertFalse(result['comparison']['confirmed'])
                self.assertEqual(len(connections.sockets), 2)

    def test_partial_frame_timeout_and_eof(self):
        chunk = ('{"value":"' + SECRET).encode()
        for first in ([(1, info(LAB)), (2, chunk)], [(1, info(LAB)), (2, chunk), (3, b'')]):
            result, _ = self.observed(first)
            self.assertEqual(result['transport']['window']['error'], 'partial-frame')
            self.assertFalse(result['comparison']['confirmed'])
        result, _ = self.observed(second=[(1, chunk)])
        self.assertEqual(result['transport']['after']['pairError'], 'partial-frame')
        self.assertFalse(result['comparison']['confirmed'])

    def test_fragmented_info_and_broadcast(self):
        before, event, after = wire(info(LAB)), wire(change()), wire(info(MAIN))
        result, _ = self.observed([(1, before[:5]), (2, before[5:]), (3, event[:9]), (4, event[9:])],
                                  [(1, after[:3]), (2, after[3:])])
        self.assertTrue(result['comparison']['confirmed'])

    def test_frame_size_limit(self):
        frame = b'{"type":"other","data":"' + SECRET.encode() + b'"}'
        exact = frame[:-2] + b'x' * (16384 - len(frame)) + frame[-2:]
        self.assertEqual(len(exact), 16384)
        result, _ = self.observed([(1, info(LAB)), (2, change()), (3, exact + b'\n')])
        self.assertTrue(result['transport']['window']['completed'])
        self.assertEqual(result['comparison']['observation']['unexpectedCount'], 1)
        result, _ = self.observed([(1, info(LAB)), (2, exact + b' \n')])
        self.assertEqual(result['transport']['window']['error'], 'oversize')
        self.assertFalse(result['comparison']['confirmed'])

    def test_full_frame_count_and_overflow(self):
        first = [(1, info(LAB))] + [(2, change())] * 15
        result, _ = self.observed(first)
        self.assertTrue(result['transport']['window']['completed'])
        self.assertEqual(result['transport']['before']['frameCount'], 16)
        self.assertEqual(result['comparison']['observation']['changeCount'], 15)
        result, _ = self.observed(first + [(2, change())])
        self.assertEqual(result['transport']['window']['error'], 'message-limit')
        self.assertEqual(result['transport']['before']['frameCount'], 17)
        self.assertFalse(result['comparison']['confirmed'])

    def test_exact_30000_ms_and_fractional_overrun(self):
        result, _ = self.observed(duration=30_000)
        self.assertEqual(result['transport']['window']['elapsedMs'], 30_000)
        self.assertTrue(result['comparison']['confirmed'])
        result, _ = self.observed(duration=30_000, overshoot_ns=1)
        self.assertEqual(result['transport']['window']['elapsedMs'], 30_001)
        self.assertEqual(result['transport']['window']['error'], 'window-over-limit')
        self.assertEqual(result['comparison']['observation']['window'], 'over-limit')
        self.assertFalse(result['comparison']['confirmed'])

    def test_default_window_has_room_for_realistic_overhead(self):
        result, _ = self.observed(duration=None, overshoot_ns=16 * MS)
        self.assertEqual(result['transport']['window']['elapsedMs'], 29_016)
        self.assertTrue(result['transport']['window']['completed'])
        self.assertTrue(result['comparison']['confirmed'])
        result, _ = self.observed(duration=None, overshoot_ns=1001 * MS)
        self.assertEqual(result['transport']['window']['elapsedMs'], 30_001)
        self.assertEqual(result['transport']['window']['error'], 'window-over-limit')
        self.assertFalse(result['comparison']['confirmed'])

    def test_select_timeout_before_deadline_does_not_shorten_window(self):
        result, _ = self.observed(early_timeout_ns=2 * MS)
        self.assertEqual(result['transport']['window']['elapsedMs'], 30)
        self.assertTrue(result['comparison']['confirmed'])

    def test_invalid_requested_window_is_rejected_without_connections(self):
        for duration in (-1, 30_001, True, 30.0, SECRET):
            with self.subTest(kind=type(duration)):
                result, connections = self.observed(duration=duration)
                self.assertEqual(result['transport']['window']['error'], 'invalid-window')
                self.assertFalse(result['comparison']['confirmed'])
                self.assertEqual(connections.sockets, [])

    def test_missing_primary_reference(self):
        result, _ = self.observed(reference=None)
        self.assertTrue(result['transport']['window']['completed'])
        self.assertFalse(result['comparison']['confirmed'])
        self.assertEqual(result['comparison']['primaryReference']['status'], 'missing')

    def test_secondary_change_and_conflict(self):
        for before, after, expected in (([], [secondary()], 'changed-ids'),
                                       ([secondary()], [secondary(path='changed')], 'changed-paths'),
                                       ([secondary(PRIMARY)], [secondary(PRIMARY)], 'unchanged')):
            result, _ = self.observed([(1, info(LAB, currentPagePathSecondaryDevices=before)), (2, change())],
                                      [(2, info(MAIN, currentPagePathSecondaryDevices=after))])
            self.assertFalse(result['comparison']['confirmed'])
            self.assertEqual(result['comparison']['secondaryComparison']['status'], expected)
            if expected == 'unchanged':
                self.assertEqual(result['comparison']['changes'][0]['primaryAssociation'], 'primary-secondary-conflict')

    def test_private_artificial_markers_in_valid_unknown_fields(self):
        entries = [secondary()]
        first = [(1, info(LAB, currentPagePathSecondaryDevices=entries, tpVersionString=SECRET)),
                 (2, change(unknown={'private': SECRET}))]
        result, _ = self.observed(first, [(2, info(MAIN, currentPagePathSecondaryDevices=entries))])
        self.assertTrue(result['comparison']['confirmed'])
        raw_path = SECRET + '-unknown-path'
        result, _ = self.observed([(1, info(raw_path)), (2, change(previousPageName=raw_path, pageName=raw_path))],
                                  [(2, info(raw_path))])
        self.assertFalse(result['comparison']['confirmed'])
        self.assertEqual(result['comparison']['changes'][0]['pageVsAfter']['exact'], 'equal')

    def test_private_artificial_markers_in_malformed_frames(self):
        for frame, expected in ((b'{"' + SECRET.encode() + b'":}\n', 'invalid-packet'),
                                (b'{"x":"' + SECRET.encode() + b'","x":0}\n', 'duplicate-key'),
                                (b'"' + SECRET.encode() + b'"\n', 'invalid-packet'),
                                (b'{"x":"' + SECRET.encode() + b'\xff"}\n', 'invalid-packet')):
            with self.subTest(expected=expected):
                result, _ = self.observed([(1, info(LAB)), (2, frame)])
                self.assertEqual(result['transport']['window']['error'], expected)
                result, _ = self.observed(second=[(1, frame)])
                self.assertEqual(result['transport']['after']['pairError'], expected)
                self.assertFalse(result['comparison']['confirmed'])

    def test_readiness_exception_never_leaks(self):
        result, _ = self.observed(ready_error=True)
        self.assertEqual(result['transport']['window']['error'], 'unavailable')
        self.assertFalse(result['comparison']['confirmed'])

    def test_repeated_capture_has_no_retained_state(self):
        first, _ = self.observed()
        first['comparison']['changes'][0]['previousPage']['alias'] = 'edited'
        second, _ = self.observed()
        self.assertTrue(second['comparison']['confirmed'])
        self.assertEqual(second['comparison']['changes'][0]['previousPage']['alias'], 'lab')
        third, _ = self.observed([(1, info(LAB))], reference=None)
        self.assertEqual(third['comparison']['changes'], [])
        self.assertEqual(third['comparison']['primaryReference']['status'], 'missing')

    def test_socketpairs_use_independent_pair_requests(self):
        ready = Event()

        def initial_frames():
            yield info(LAB)
            if ready.wait(2):
                yield change()

        first, second = Peer(initial_frames()), Peer([info(MAIN)])
        peers = iter((first, second))

        @contextmanager
        def connect():
            peer = next(peers)
            if peer is second:
                self.assertEqual(first.trailing, b'')
            with peer.connect() as sock:
                yield sock

        result = capture(connect, observation_ms=120, on_ready=ready.set, primary_reference=PRIMARY)
        self.assertTrue(result['comparison']['confirmed'], result)
        self.assertNotIn(SECRET, json.dumps(result))
        self.assertEqual(first.wire, [{'type': 'pair', 'id': ID}])
        self.assertEqual(second.wire, [{'type': 'pair', 'id': ID}])
        self.assertEqual((first.trailing, second.trailing), (b'', b''))


class RealtimeDefaultTest(unittest.TestCase):
    def test_default_socketpairs_with_real_monotonic_clock(self):
        """Separater 29-s-Nachweis, Gegenstelle bleibt bis zur Grenze offen."""
        ready = Event()
        pairs, closed, errors = [], [], []

        @contextmanager
        def connect():
            number = len(closed) + 1
            self.assertIn(number, (1, 2))
            client, peer = socket.socketpair()

            def serve():
                try:
                    with peer:
                        channel = Channel(peer)
                        pairs.append(channel.receive(4))
                        channel.send(info(LAB if number == 1 else MAIN))
                        if number == 1:
                            if not ready.wait(4):
                                raise RuntimeError('readiness-timeout')
                            channel.send(change())
                        peer.settimeout(35)
                        closed.append((number, peer.recv(1) == b''))
                except Exception as exc:
                    errors.append(type(exc).__name__)

            thread = Thread(target=serve)
            thread.start()
            try:
                with client:
                    yield client
            finally:
                thread.join(3)
                if thread.is_alive():
                    peer.close()
                    thread.join(3)
                    raise RuntimeError('synthetic-peer-timeout')
                self.assertEqual(closed, [(index, True) for index in range(1, number + 1)])

        result = capture(connect, on_ready=ready.set, primary_reference=PRIMARY)
        self.assertEqual(errors, [])
        self.assertEqual(pairs, [{'type': 'pair', 'id': ID}] * 2)
        self.assertEqual(closed, [(1, True), (2, True)])
        self.assertTrue(result['comparison']['confirmed'], result)
        elapsed = result['transport']['window']['elapsedMs']
        self.assertGreaterEqual(elapsed, 29_000)
        self.assertLessEqual(elapsed, 30_000)
        self.assertNotIn(SECRET, json.dumps(result))
        print(f'Standardfenster tatsächlich gemessen: {elapsed} ms')


if __name__ == '__main__':
    unittest.main()
