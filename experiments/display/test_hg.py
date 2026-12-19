"""HG01/HG02 mit isolierter Gegenstelle. Keine Verbindung zu Touch Portal."""
from contextlib import contextmanager
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import socket
from threading import Thread
import unittest

from paket import PHONE_ID, build, manifest
from probe import Channel, ID, Pair, Stop, connections, navigate, read, snapshot
from switch import approve, consume, dispatch, identity
from measure import Motion, main as measurement

LAB = 'FX Sichtprobe r001'
TABLET = 'synthetic-secondary'
BEFORE = Pair('main', 'lab', TABLET)
PHONE = 'synthetic-primary'


def info(primary='(main)', secondary=LAB, device=TABLET):
    return dict(type='info', pluginVersion=1, pluginId=ID, settings=[{'hidden': 'private'}],
                currentPagePathMainDevice='\\'+primary+'.tml',
                currentPagePathSecondaryDevices=[
                    dict(currentPagePath='\\'+secondary+'.tml', tpDeviceId=device)])


def changed(**values):
    return dict(dict(type='broadcast', event='pageChange', previousPageName=LAB,
                     pageName='(main)', deviceId=TABLET), **values)


class Fixture:
    def __init__(self, *, first=None, last=None, messages=None, early=False):
        self.replies = [first or info(), last or info(secondary='(main)')]
        self.messages = [changed()] if messages is None else messages
        self.early = early
        self.wire = []

    @contextmanager
    def connect(self):
        client, peer = socket.socketpair()
        def serve():
            with peer:
                try:
                    c = Channel(peer)
                    self.wire.append(c.receive(1))
                    c.send(self.replies.pop(0))
                    if self.early:
                        c.send(changed())
                    self.wire.append(c.receive(1))
                    for msg in self.messages:
                        c.send(msg)
                    self.wire.append(c.receive(1))
                except (Stop, OSError):
                    return
        thread = Thread(target=serve)
        thread.start()
        try:
            with client:
                yield client
        finally:
            thread.join(2)
            if thread.is_alive():
                raise RuntimeError('thread')


class HG(unittest.TestCase):
    def test_connections(self):
        for devices, count in [(None, None), ([], 0), ([{}, {}], 2)]:
            data = dict(info(), currentPagePathSecondaryDevices=devices)
            f = Fixture(first=data)
            self.assertEqual(connections(f.connect, TABLET),
                             dict(primary='main', secondaryCount=count,
                                  secondary='unknown', secondaryMatchesA1=None))
            self.assertEqual(f.wire, [dict(type='pair', id=ID)])
            with self.assertRaisesRegex(Stop, 'secondary-count'):
                snapshot(data)

    def test_reconnect(self):
        for device in [TABLET, 'changed-id']:
            data = dict(info(device=device), currentPagePathMainDevice='')
            f = Fixture(first=data)
            self.assertEqual(connections(f.connect, TABLET),
                             dict(primary='unknown', secondaryCount=1, secondary='lab',
                                  secondaryMatchesA1=device == TABLET))
            with self.assertRaisesRegex(Stop, 'start'):
                navigate(f.connect, snapshot(data), 'main', lambda d: True, {})
            self.assertEqual(f.wire, [dict(type='pair', id=ID)])
        self.assertEqual(connections(Fixture().connect, TABLET),
                         dict(primary='main', secondaryCount=1, secondary='lab',
                              secondaryMatchesA1=True))

    def test_motion_counts(self):
        points = iter([(801, 902), (801, 902), (803, 902), None, (805, 905), (805, 906)])
        counter = Motion(points.__next__)
        for _ in range(6):
            counter.sample()
        self.assertEqual(counter.stats, dict(samples=6, missing=1, comparisons=3, changed=2))

    def test_motion_optional(self):
        def fake_measure(read, cmd, timeout, control_seconds, *, on_running):
            self.assertEqual(cmd[-1], '--read')
            if on_running is not None:
                on_running()
                on_running()
            return {'stable': True}, 0, b'{}'

        with patch('measure.reader'), patch('measure.measure', side_effect=fake_measure), \
                patch('measure.pointer_reader', return_value=lambda: (850, 944)) as pointer:
            with patch('sys.stdout', new_callable=StringIO) as out:
                measurement(['--read'])
                self.assertNotIn('motion', json.loads(out.getvalue()))
                pointer.assert_not_called()
            with patch('sys.stdout', new_callable=StringIO) as out:
                measurement(['--mouse', '--read'])
                self.assertEqual(json.loads(out.getvalue())['motion'],
                                 dict(samples=2, missing=0, comparisons=1, changed=0))
            with self.assertRaises(ValueError):
                measurement(['--mouse', '--send-other'])

    def test_one_shot(self):
        with TemporaryDirectory() as work:
            root = Path(work)
            file = root/'review.json'
            (root/'pages').mkdir()
            (root/'plugins/fxhg').mkdir(parents=True)
            for name in ['events.dat','flows.dat','pages/'+LAB+'.tml','pages/(main).tml',
                         'plugins/fxhg/entry.tp']:
                (root/name).write_bytes(b'test')
            approve(root, 'lab', file)
            self.assertTrue(consume(root, 'lab', file))
            with self.assertRaisesRegex(Stop, 'no-review'):
                consume(root, 'lab', file)
            approve(root, 'main', file)
            with self.assertRaisesRegex(Stop, 'wrong-review'):
                consume(root, 'lab', file)
            with patch('switch.time.time', return_value=1):
                approve(root, 'lab', file)
            with self.assertRaisesRegex(Stop, 'review-expired'):
                consume(root, 'lab', file)
            approve(root, 'lab', file)
            (root/'events.dat').write_bytes(b'changed')
            with self.assertRaisesRegex(Stop, 'review-changed'):
                consume(root, 'lab', file)

    def test_archive(self):
        self.assertEqual(build()['members'], ['fxhg/entry.tp'])
        self.assertEqual([x['id'] for x in manifest()['categories'][0]['events']],
                         [ID+'.tablet.main', ID+'.tablet.lab'])

    def test_read_only(self):
        fixture = Fixture()
        pair = read(fixture.connect)
        self.assertEqual(fixture.wire, [dict(type='pair', id=ID)])
        self.assertEqual(pair.public(), {'primary':'main', 'secondary':'lab'})
        self.assertNotIn(TABLET, repr(pair))

    def test_phone_archive(self):
        self.assertEqual(build(True)['members'], ['fxhgphone/entry.tp'])
        self.assertNotIn('plugin_start_cmd', manifest(True))
        self.assertEqual([x['id'] for x in manifest(True)['categories'][0]['events']],
                         [PHONE_ID+'.phone.main', PHONE_ID+'.phone.lab'])

    def test_phone_review(self):
        with TemporaryDirectory() as work, patch('switch.tablet_id', return_value=TABLET), \
                patch('switch.digest', return_value='sample'):
            root = Path(work)
            file = root/'review.json'
            for value in (TABLET, '', ' '):
                with self.assertRaises(Stop):
                    approve(root, 'lab', file, value)
            approve(root, 'lab', file, PHONE)
            self.assertNotIn(PHONE, file.read_text())
            doc = consume(root, 'lab', file, True)
            self.assertEqual(doc['primary'], identity(PHONE, doc['salt']))
            self.assertNotEqual(doc['primary'], identity(TABLET, doc['salt']))
            with self.assertRaisesRegex(Stop, 'no-review'):
                consume(root, 'lab', file, True)
            approve(root, 'lab', file, PHONE)
            with self.assertRaisesRegex(Stop, 'wrong-device'):
                consume(root, 'lab', file, False)

    def test_phone_routes(self):
        for start, target, old, new in [('main','lab','(main)',LAB), ('lab','main',LAB,'(main)')]:
            f = Fixture(first=dict(info(old), pluginId=PHONE_ID),
                        last=dict(info(new), pluginId=PHONE_ID),
                        messages=[changed(previousPageName=old, pageName=new, deviceId=PHONE)])
            result = {}
            navigate(f.connect, Pair(start, 'lab', TABLET), target, lambda d: d == TABLET,
                     result, primary_matches=lambda d: d == PHONE, quiet=.04)
            self.assertEqual(result['after'], dict(primary=target, secondary='lab'))
            self.assertTrue(result['pageChange']['matchesPrimary'])
            self.assertNotIn(PHONE, repr(result))
            pair = dict(type='pair', id=PHONE_ID)
            self.assertEqual(f.wire, [pair, dict(type='triggerEvent',
                             eventId=PHONE_ID+'.phone.'+target, states={}), pair])

    def test_phone_dispatch(self):
        first = dict(info(), pluginId=PHONE_ID)
        f = Fixture(first=first, last=dict(info(LAB), pluginId=PHONE_ID),
                    messages=[changed(previousPageName='(main)', pageName=LAB, deviceId=PHONE)])
        f.replies.insert(0, first)
        with TemporaryDirectory() as work, patch('switch.installed', return_value=Path(work)), \
                patch('switch.PHONE_STAMP', Path(work)/'phone.json'), \
                patch('switch.tablet_id', return_value=TABLET), \
                patch('switch.digest', return_value='sample'), patch('builtins.input', return_value=PHONE), \
                patch('switch.local', side_effect=lambda phone: f.connect()) as connect:
            result = {}
            dispatch('--review-phone-lab', {})
            connect.assert_not_called()
            dispatch('--send-phone-lab', result)
            self.assertTrue(result['verified'])
            with self.assertRaisesRegex(Stop, 'no-review'):
                dispatch('--send-phone-lab', {})
            self.assertEqual([msg['type'] for msg in f.wire], ['pair','pair','triggerEvent','pair'])
            self.assertEqual(f.wire[2]['eventId'], PHONE_ID+'.phone.lab')
            self.assertNotIn(PHONE, repr(result))

    def test_phone_guards(self):
        start = dict(info(), pluginId=PHONE_ID)
        change = changed(previousPageName='(main)', pageName=LAB, deviceId=PHONE)
        for code, before, args, sent in [
                ('tablet', Pair('main','main',TABLET), {}, 0),
                ('tablet', Pair('main','lab',PHONE), {}, 0),
                ('pair-refused', BEFORE, dict(first=info()), 0),
                ('context-change', BEFORE, dict(early=True), 0),
                ('unassigned', BEFORE, dict(messages=[dict(change, deviceId=TABLET)]), 1),
                ('unassigned', BEFORE, dict(messages=[dict(change, deviceId='third')]), 1),
                ('unassigned', BEFORE, dict(messages=[dict(change, deviceId=None)]), 1),
                ('additional-message', BEFORE, dict(messages=[change, change]), 1),
                ('different-end', BEFORE, dict(messages=[change],
                    last=dict(info(LAB, '(main)'), pluginId=PHONE_ID)), 1)]:
            f = Fixture(**{'first':start, **args})
            with self.subTest(code=code), self.assertRaisesRegex(Stop, code):
                navigate(f.connect, before, 'lab', lambda d: d == TABLET, {},
                         primary_matches=lambda d: d == PHONE, quiet=.04)
            self.assertEqual(sum(m['type']=='triggerEvent' for m in f.wire), sent)

    def test_ambiguous(self):
        for extra in [dict(currentPagePathSecondaryDevices=x) for x in
                      (None, [], [{}], [1], [{}, {}])] + [
                dict(status='error'), dict(pluginId='other'), dict(pluginVersion=2)]:
            with self.subTest(extra=extra), self.assertRaises(Stop):
                snapshot({**info(), **extra})
        self.assertEqual(snapshot(info(primary='sub/(main)')).primary, 'other')
        self.assertEqual(snapshot({**info(), 'currentPagePathMainDevice':''}).primary, 'unknown')

    def test_both_routes(self):
        reverse = Fixture(first=info(secondary='(main)'), last=info(),
                          messages=[changed(pageName=LAB, previousPageName='(main)')])
        for fixture, start, target in [(Fixture(), BEFORE, 'main'),
                                       (reverse, Pair('main','main',TABLET), 'lab')]:
            result = {}
            navigate(fixture.connect, start, target, lambda dev: dev == TABLET, result, quiet=.04)
            self.assertEqual(result['after'], dict(primary='main', secondary=target))
            self.assertEqual(result['pageChange'], dict(hasDevice=True, matchesSecondary=True,
                                                        source=start.secondary, target=target))
            self.assertNotIn(TABLET, repr(result))
            pair = dict(type='pair', id=ID)
            self.assertEqual(fixture.wire, [pair, dict(type='triggerEvent',
                             eventId=ID+'.tablet.'+target, states={}), pair])

    def test_blocks(self):
        for code, args, target in [('route', {}, 'foreign'), ('start', {}, 'lab'),
                                   ('binding', {}, 'main'), ('context-change', dict(early=True), 'main'),
                                   ('different-start', dict(first=info(device='other')), 'main')]:
            f = Fixture(**args)
            with self.subTest(code=code), self.assertRaisesRegex(Stop, code):
                navigate(f.connect, BEFORE, target, lambda _: False, {}, quiet=.05)
            self.assertFalse(any(m['type']=='triggerEvent' for m in f.wire))

    def test_no_retry(self):
        for code, args in [('unassigned', dict(messages=[changed(deviceId='other')])),
                           ('unassigned', dict(messages=[changed(deviceId=None)])),
                           ('wrong-source', dict(messages=[changed(previousPageName='other')])),
                           ('wrong-target', dict(messages=[changed(pageName=LAB)])),
                           ('additional-message', dict(messages=[changed(), changed()])),
                           ('unexpected-message', dict(messages=[info()])),
                           ('no-broadcast', dict(messages=[])),
                           ('different-end', dict(last=info(primary=LAB, secondary='(main)'))),
                           ('different-end', dict(last=info(device='other')))]:
            f = Fixture(**args)
            with self.subTest(code=code), self.assertRaisesRegex(Stop, code):
                navigate(f.connect, BEFORE, 'main', lambda _: True, {}, quiet=.05, timeout=.2)
            self.assertEqual(sum(m['type']=='triggerEvent' for m in f.wire), 1)

    def test_incomplete_change(self):
        notice = changed(pageName='private', previousPageName=None)
        del notice['deviceId']
        fixture = Fixture(messages=[notice])
        result = {}
        with self.assertRaisesRegex(Stop, 'unassigned'):
            navigate(fixture.connect, BEFORE, 'main', lambda _: True, result, quiet=.04)
        self.assertEqual(result['pageChange'], dict(hasDevice=False, matchesSecondary=False,
                                                    source='unknown', target='other'))
        self.assertNotIn('private', repr(result))

    def test_bad_frame(self):
        for raw, reason in [(b'{"type":1,"type":2}\n', 'duplicate-key'), (b'x'*16385,'oversize'),
                            (b'{','partial-frame')]:
            a, b = socket.socketpair()
            with a,b:
                a.sendall(raw)
                with self.assertRaisesRegex(Stop, reason):
                    Channel(b).receive(.05)


if __name__ == '__main__':
    unittest.main()
