"""HG03 und HG04 rein lokal. Temporäre Archive und synthetischer Kanal."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import werkbank as w
from labortext import Stop, guard, pages, send_once
from probe import LAB
from sichtprobe_test import simulate


class Fixture:
    def __init__(self):
        self.sent = []
        self.info = dict(type='info', pluginId=w.PLUGIN, pluginVersion=1,
                         currentPagePathMainDevice=w.TITLE+'.tml',
                         currentPagePathSecondaryDevices=[
                             dict(currentPagePath=LAB+'.tml', tpDeviceId='fake')])
        self.context = None

    def send(self, message):
        self.sent.append(message)

    def receive(self, timeout):
        return self.info if timeout == 4 else self.context


class TestWerkbank(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        patcher = patch.multiple(w, START=self.root/'start', FINAL=self.root/'final',
                                 MODULE=self.root/'module')
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_roundtrip(self):
        w.build('create')
        before = w.read(w.START, w.archive(w.initial()))
        out = w.build('edit')
        after = w.read(w.FINAL, w.archive(w.edit(w.initial())))
        self.assertEqual(out, w.build('edit'))
        self.assertEqual(before, w.read(w.START, w.archive(w.initial())))
        self.assertEqual({k for k in before if before[k] != after[k]}, {'BG','BTN_MARGIN','BUTTONS'})
        self.assertEqual(after['BTN_MARGIN'], 3)
        left, middle, right = after['BUTTONS'][0][:3]
        self.assertEqual([left['T'], middle['T'], right['T']], ['Neu', '–', 'Test'])
        self.assertEqual(before['BUTTONS'][0][0]['id'], left['id'])
        self.assertEqual(sum(bool(b) for row in after['BUTTONS'] for b in row), 3)
        for button in (before['BUTTONS'][0][0], left, right):
            simulate(button)
        self.assertEqual(middle['A'], [])
        self.assertEqual(middle['E'][0]['kTxt'], '${value:de.fxde84.fxhgtext.label}')
        manifest = w.read(w.MODULE, w.package([(w.MEMBER, w.manifest())]))
        self.assertEqual(set(manifest), {'api','version','name','id','categories'})
        self.assertEqual(manifest['categories'][0]['states'][0]['default'], 'Bereit')

    def test_reject_modified(self):
        for key in ('KEY_TITLE','BUTTONS','KEY_ID'):
            draft = w.initial()
            draft[key] = None
            with self.assertRaises(ValueError):
                w.edit(draft)
        w.START.write_bytes(b'changed')
        for step in ('create', 'edit', 'overwrite'):
            with self.assertRaises(ValueError):
                w.build(step)
        self.assertFalse(w.FINAL.exists())
        self.assertEqual(w.START.read_bytes(), b'changed')

    def test_changed_target(self):
        w.build('create')
        w.FINAL.write_bytes(b'preserve')
        with self.assertRaises(ValueError):
            w.build('edit')
        self.assertEqual(w.FINAL.read_bytes(), b'preserve')
        self.assertFalse(w.MODULE.exists())

    def test_installed(self):
        folder = self.root/'plugins'/'fxhgtext'
        folder.mkdir(parents=True)
        entry = folder/'entry.tp'
        entry.write_text(json.dumps(w.manifest()))
        target = self.root/'pages'/(w.TITLE+'.tml')
        target.parent.mkdir()
        obj = w.edit(w.initial())
        target.write_text(json.dumps(obj))
        for name in ('values.tp','events.dat','flows.dat'):
            (self.root/name).write_bytes(b'[]')
        with patch('labortext.tablet_id', return_value='fake'):
            self.assertEqual(guard(self.root), 'fake')
        (self.root/'events.dat').write_text(w.STATE)
        with self.assertRaisesRegex(Stop, 'foreign-reference'):
            guard(self.root)
        (self.root/'events.dat').write_bytes(b'[]')
        obj['BUTTONS'][0][1]['E'][0]['kTxt'] = 'fake'
        target.write_text(json.dumps(obj))
        with self.assertRaisesRegex(Stop, 'binding'):
            guard(self.root)
        entry.write_text('{}')
        with self.assertRaisesRegex(Stop, 'manifest'):
            guard(self.root)

    def test_state_only(self):
        for secondary in (LAB, w.TITLE):
            for step, value in (('change','Hallo'), ('reset','Bereit')):
                channel = Fixture()
                channel.info['currentPagePathSecondaryDevices'][0]['currentPagePath'] = secondary+'.tml'
                before = pages(channel.info, 'fake')
                send_once(channel, step, 'fake', before, lambda: 'fake', {})
                self.assertEqual(channel.sent, [dict(type='pair', id=w.PLUGIN),
                                               dict(type='stateUpdate', id=w.STATE, value=value)])
        # Bei einer Meldung nach dem Versand bleibt der Sendeversuch sichtbar.
        channel = Fixture()
        channel.receive = lambda timeout: channel.info if timeout == 4 else ({} if timeout == 1 else None)
        result = {}
        with self.assertRaisesRegex(Stop, 'message'):
            send_once(channel, 'reset', 'fake', pages(channel.info, 'fake'), lambda: 'fake', result)
        self.assertEqual(result, dict(attempted=True, sent=True))
        self.assertEqual(len(channel.sent), 2)

    def test_no_send(self):
        for reason in ('id', 'plugin', 'version', 'extra', 'wrong', 'step', 'context', 'guard', 'start'):
            channel = Fixture()
            before = pages(channel.info, 'fake')
            devices = channel.info['currentPagePathSecondaryDevices']
            match reason:
                case 'id': devices[0]['tpDeviceId'] = 'other'
                case 'plugin': channel.info['pluginId'] = 'other'
                case 'version': channel.info['pluginVersion'] = 2
                case 'extra': devices.append({})
                case 'wrong': devices[0]['currentPagePath'] = 'other.tml'
                case 'context': channel.context = {}
                case 'start': before['primary'] = 'main'
            with self.assertRaises(Stop, msg=reason):
                send_once(channel, 'other' if reason == 'step' else 'change', 'fake',
                          before, lambda: None if reason == 'guard' else 'fake', {})
            self.assertFalse(any(m['type'] != 'pair' for m in channel.sent))


if __name__ == '__main__':
    unittest.main()
