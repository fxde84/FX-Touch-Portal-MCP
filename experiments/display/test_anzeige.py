"""HG05 · Archivmodell, lokaler Testbestand und synthetischer Kanal."""
from base64 import b64decode
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch
from zipfile import ZipFile
from zlib import decompress

import anzeige as a
import laboranzeige as live
from probe import LAB, Stop
from test_werkbank import Fixture
from bauen import color


def simulate(buttons, value, view):
    for i, button in enumerate(buttons):
        enabled = False
        for r in button['E']:
            assert r['kIEn']
            if r['KEY_TYPE'] == 'ON_STATE_AWARENESS_CHANGE':
                assert r['KEY_STATE_ID'] == a.PHASE and r['kCSC'] == 0
                enabled = r['KEY_STATE'] == value
            elif enabled:
                if r['KEY_TYPE'] == 'PLUGIN_VISUALS_CHANGE':
                    assert r['kCT'] == 3
                    view[i][1] = r['kSI']
                else:
                    assert r['KEY_TYPE'] == 'CHANGE_BUTTON_VISUALS_ACTION'
                    assert r['KEY_IS_CHANGE_BG_COLOR'] and not r['KEY_IS_CHANGE_TITLE']
                    assert r['KEY_START_COLOR'] == r['KEY_END_COLOR']
                    view[i][0] = r['KEY_START_COLOR']


def channel():
    c = Fixture()
    c.info.update(pluginId=a.PLUGIN, currentPagePathMainDevice=a.TITLE+'.tml')
    return c


class TestAnzeige(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        ctx = patch.multiple(a, MODULE=self.root/'test.tpp', PAGE=self.root/'test.tpz2')
        ctx.start()
        self.addCleanup(ctx.stop)

    def test_packages(self):
        self.assertEqual(a.build(), a.build())
        with ZipFile(a.MODULE) as z:
            data = json.loads(z.read(a.MEMBER))
        self.assertEqual(set(data), {'id','api','version','name','categories'})
        group, = data['categories']
        self.assertFalse(group['actions'] or group['events'] or group['connectors'])
        phase, ring, plus = group['states']
        self.assertEqual(phase['valueChoices'], ['Start','Farbe','Symbol','Gruppe','Basis'])
        for item, name, center in ((ring, 'ring', 0), (plus, 'plus', 255)):
            self.assertEqual(item['id'], a.PLUGIN+'.'+name)
            raw = b64decode(item['default'], validate=True)
            self.assertEqual(raw[:8], b'\x89PNG\r\n\x1a\n')
            self.assertEqual(raw[16:26], bytes([0,0,0,96,0,0,0,96,8,6]))
            pixels = decompress(raw[41:41+int.from_bytes(raw[33:37], 'big')])
            self.assertEqual(len(pixels), 385*96)
            self.assertEqual(pixels[48*385+48*4+4], center)
            self.assertEqual(pixels[4], 0)
        a.PAGE.write_bytes(b'changed')
        with self.assertRaises(ValueError):
            a.build()
        self.assertEqual(a.PAGE.read_bytes(), b'changed')

    def test_sequence(self):
        a.build()
        with ZipFile(a.PAGE) as z:
            data = json.loads(z.read('data.json'))
        self.assertEqual((data['values'],data['flows']), ([],[]))
        page, = data['pages']
        buttons = [b for row in json.loads(page)['BUTTONS'] for b in row if b]
        self.assertEqual(len(buttons), 3)
        self.assertTrue(all(not b['A'] and not b['C'] for b in buttons))
        blue, teal = color('2766C7'), color('007F69')
        ring, plus = a.PLUGIN+'.ring', a.PLUGIN+'.plus'
        view = [[b['BG'], None] for b in buttons]
        base = [[blue,None],[blue,ring],[blue,ring]]
        for value, expected in [('Basis',base), ('Farbe',[[teal,None],*base[1:]]),
                                ('Basis',base), ('Symbol',[base[0],[blue,plus],base[2]]),
                                ('Basis',base), ('Gruppe',[[teal,None],[blue,plus],[teal,plus]]),
                                ('Basis',base)]:
            simulate(buttons, value, view)
            self.assertEqual(view, expected)

    def test_guard(self):
        entry = self.root/'plugins'/a.MEMBER
        entry.parent.mkdir(parents=True)
        entry.write_text(json.dumps(a.manifest()))
        path = self.root/'pages'/(a.TITLE+'.tml')
        path.parent.mkdir()
        for name in ('values.tp','events.dat','flows.dat'):
            (self.root/name).write_bytes(b'[]')
        for case in ('ok','saved','title','raw','missing','hidden','binding','hold','action',
                     'extra','foreign','manifest'):
            obj = a.layout()
            b = obj['BUTTONS'][0][0]
            match case:
                case 'saved' | 'title' | 'raw' | 'missing':
                    record = b['E'][1]
                    del record['KEY_TITLE']
                    record.update(kiTF=False, kiTOV=False, kiTOH=False,
                                  KEY_IS_CHANGE_BG_COLOR_RAW=case == 'raw')
                    if case == 'title':
                        record['KEY_IS_CHANGE_TITLE'] = True
                    if case == 'missing':
                        del record['KEY_START_COLOR']
                case 'hidden': obj['BUTTONS'][14][14] = b
                case 'binding': b['E'][0]['KEY_STATE_ID'] = 'other'
                case 'hold': b['HA'] = [{}]
                case 'action': b['A'] = [{}]
                case 'extra': b['E'].append({})
                case 'foreign': (self.root/'events.dat').write_text(a.PHASE)
                case 'manifest':
                    (self.root/'events.dat').write_text('[]')
                    entry.write_text('{}')
            path.write_text(json.dumps(obj))
            with patch('laboranzeige.tablet_id', return_value='fake'):
                if case in ('ok','saved'):
                    self.assertEqual(live.guard(self.root), 'fake')
                else:
                    with self.assertRaises(Stop, msg=case):
                        live.guard(self.root)

    def test_single(self):
        for step, value in a.STEPS.items():
            c = channel()
            live.send_once(c, step, 'fake', live.EXPECTED, lambda: 'fake', {})
            self.assertEqual(c.sent, [dict(type='pair',id=a.PLUGIN),
                                      dict(type='stateUpdate',id=a.PHASE,value=value)])

    def test_inspect(self):
        with patch.object(live, 'installed'), patch.object(live, 'guard'), \
                patch.object(live, 'observe', return_value=live.EXPECTED), \
                patch.object(live.socket, 'create_connection') as connect:
            result = {}
            live.run('inspect', result)
            connect.assert_not_called()
            self.assertEqual(result, dict(before=live.EXPECTED))

    def test_block(self):
        for case in ('step','before','id','version','primary','secondary','extra','context','guard'):
            c, before = channel(), dict(live.EXPECTED)
            devices = c.info['currentPagePathSecondaryDevices']
            match case:
                case 'before': before['primary'] = 'other'
                case 'id': c.info['pluginId'] = 'other'
                case 'version': c.info['pluginVersion'] = 2
                case 'primary': c.info['currentPagePathMainDevice'] = LAB+'.tml'
                case 'secondary': devices[0]['tpDeviceId'] = 'other'
                case 'extra': devices.append({})
                case 'context': c.context = {}
            with self.assertRaises(Stop, msg=case):
                live.send_once(c, 'other' if case == 'step' else 'group', 'fake',
                               before, lambda: None if case == 'guard' else 'fake', {})
            self.assertTrue(all(m['type'] == 'pair' for m in c.sent))

    def test_no_retry(self):
        c, result = channel(), {}
        c.receive = lambda t: c.info if t == 4 else ({} if t == 1 else None)
        with self.assertRaisesRegex(Stop, 'message'):
            live.send_once(c, 'reset', 'fake', live.EXPECTED, lambda: 'fake', result)
        self.assertEqual(result, dict(attempted=True, sent=True))
        self.assertEqual(len(c.sent), 2)


if __name__ == '__main__':
    unittest.main()
