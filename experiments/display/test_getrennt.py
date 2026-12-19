"""HG07 · Archivprüfung und zwei getrennte Zustände, ohne Live-Verbindung."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from unittest import TestCase, main
from unittest.mock import patch
from zipfile import ZipFile

import anzeige as a
import getrennt as g
import solo
from bauen import color
from probe import Stop
from test_anzeige import channel


def fixture(target):
    c = channel()
    c.info.update(pluginId=g.TARGETS[target].PLUGIN, currentPagePathMainDevice=solo.TITLE+'.tml')
    c.info['currentPagePathSecondaryDevices'][0]['currentPagePath'] = '/' + a.TITLE + '.tml'
    return c


def apply_event(buttons, view, update):
    for button, field in zip(buttons, view, strict=True):
        enabled = False
        for r in button['E']:
            if r['KEY_TYPE'] == 'ON_STATE_AWARENESS_CHANGE':
                enabled = r['KEY_STATE_ID'] == update['id'] and r['KEY_STATE'] == update['value']
            elif enabled:
                if r['KEY_TYPE'] == 'PLUGIN_VISUALS_CHANGE':
                    field[1] = r['kSI'].split('.')[-1]
                elif r['KEY_TYPE'] == 'CHANGE_BUTTON_VISUALS_ACTION':
                    field[0] = r['KEY_START_COLOR']
                else:
                    raise AssertionError('unexpected action')


class TestSplit(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        p = patch.multiple(solo, MODULE=self.root/'a.tpp', PAGE=self.root/'a.tpz2')
        p.start()
        self.addCleanup(p.stop)

    def test_package(self):
        self.assertEqual(solo.build(), solo.build())
        with ZipFile(solo.MODULE) as z:
            self.assertEqual(z.namelist(), [solo.MEMBER])
            spec = json.loads(z.read(solo.MEMBER))
        with ZipFile(solo.PAGE) as z:
            self.assertEqual(z.namelist(), ['version.json','data.json'])
            data = json.loads(z.read('data.json'))
        self.assertEqual((data['values'],data['flows']), ([],[]))
        page, = data['pages']
        self.assertEqual(json.loads(page), solo.layout())
        self.assertEqual(spec, solo.manifest())
        self.assertEqual(set(spec), {'api','version','id','name','categories'})
        group, = spec['categories']
        self.assertFalse(group['actions'] or group['events'] or group['connectors'])
        self.assertNotIn(a.PLUGIN, page+json.dumps(spec))
        self.assertNotIn(solo.PLUGIN, json.dumps([a.layout(),a.manifest()]))
        ids = {s['id'] for s in group['states']}
        self.assertEqual(ids, {solo.PHASE,solo.PLUGIN+'.ring',solo.PLUGIN+'.plus'})
        buttons = [b for row in json.loads(page)['BUTTONS'] for b in row if b]
        self.assertEqual(len(buttons), 3)
        for b in buttons:
            self.assertFalse(b['A'] or b['C'])
            for r in b['E']:
                self.assertIn(r['KEY_TYPE'], ('ON_STATE_AWARENESS_CHANGE',
                             'CHANGE_BUTTON_VISUALS_ACTION','PLUGIN_VISUALS_CHANGE'))
                if 'kSI' in r:
                    self.assertIn(r['kSI'], ids)
        solo.PAGE.write_bytes(b'changed')
        with self.assertRaises(ValueError):
            solo.build()

    def test_crossed(self):
        blue, teal = color('2766C7'), color('007F69')
        base = [[blue,None],[blue,'ring'],[blue,'ring']]
        colored = [[teal,None],*base[1:]]
        icon = [base[0],[blue,'plus'],base[2]]
        views = [[[blue,None] for _ in range(3)],deepcopy(base)]
        pages = [m.layout()['BUTTONS'][0][:3] for m in (solo,a)]
        for target, step, phone, tablet in (
            ('phone','reset',base,base),
            ('phone','color',colored,base), ('tablet','icon',colored,icon),
            ('phone','reset',base,icon), ('tablet','reset',base,base),
            ('tablet','color',base,colored), ('phone','icon',icon,colored),
            ('tablet','reset',icon,base), ('phone','reset',base,base)):
            c = fixture(target)
            mod = solo if target == 'phone' else a
            g.send_once(c,target,step,'fake',lambda:'fake',dict(before=g.EXPECTED))
            self.assertEqual(c.sent, [dict(type='pair',id=mod.PLUGIN),
                                      dict(type='stateUpdate',id=mod.PHASE,value=a.STEPS[step])])
            for buttons, view in zip(pages,views):
                apply_event(buttons,view,c.sent[1])
            self.assertEqual(views,[phone,tablet])

    def test_profile(self):
        for args in ([], ['color'], ['phone','group'], ['phone','reset','tablet'],
                     ['tablet','other'], ['both','icon'], ['inspect','icon']):
            with self.assertRaises(Stop):
                g.parse(args)
        for target in ('phone','tablet'):
            for step in ('color','icon','reset'):
                self.assertEqual(g.parse([target, step]), (target,step))

    def test_guard(self):
        for mod in (a,solo):
            file = self.root/'plugins'/mod.MEMBER
            file.parent.mkdir(parents=True)
            file.write_text(json.dumps(mod.manifest()))
            path = self.root/'pages'/(mod.TITLE+'.tml')
            path.parent.mkdir(exist_ok=True)
            path.write_text(json.dumps(mod.layout()))
        for name in ('values.tp','events.dat','flows.dat'):
            (self.root/name).write_bytes(b'[]')
        with patch('laboranzeige.tablet_id',return_value='fake'):
            self.assertEqual(g.guard(self.root),'fake')
            for ref in (a.PHASE,solo.PHASE):
                (self.root/'events.dat').write_text(ref)
                with self.assertRaisesRegex(Stop,'foreign-reference'):
                    g.guard(self.root)
            (self.root/'events.dat').write_bytes(b'[]')
            obj = solo.layout()
            obj['BUTTONS'][0][1]['E'][0]['KEY_STATE_ID'] = a.PHASE
            path.write_text(json.dumps(obj))
            with self.assertRaises(Stop):
                g.guard(self.root)

    def test_fail_closed(self):
        for case in ('initial','same','reverse','extra','tablet','plugin','manifest','message'):
            c = fixture('phone')
            devices = c.info['currentPagePathSecondaryDevices']
            result = dict(before=g.EXPECTED)
            match case:
                case 'initial': result['before'] = dict(primary='display',secondary='display')
                case 'same': devices[0]['currentPagePath'] = solo.TITLE+'.tml'
                case 'reverse':
                    c.info['currentPagePathMainDevice'] = a.TITLE+'.tml'
                    devices[0]['currentPagePath'] = solo.TITLE+'.tml'
                case 'extra': devices.append({})
                case 'tablet': devices[0]['tpDeviceId'] = 'other'
                case 'plugin': c.info['pluginId'] = a.PLUGIN
                case 'message': c.context = {}
            with self.assertRaises(Stop, msg=case):
                g.send_once(c,'phone','icon','fake',lambda:None if case=='manifest' else 'fake',result)
            self.assertTrue(all(m['type']=='pair' for m in c.sent))

    def test_inspect(self):
        with patch.object(g,'installed'), patch.object(g,'guard'), \
                patch.object(g,'observe',return_value=g.EXPECTED), \
                patch.object(g.socket,'create_connection') as connect:
            result = {}
            g.run(['inspect'],result)
            self.assertEqual(result,dict(before=g.EXPECTED))
            connect.assert_not_called()

    def test_no_retry(self):
        c, result = fixture('tablet'), {}
        with patch.object(g,'installed'), patch.object(g,'guard',return_value='fake'), \
                patch.object(g,'observe',side_effect=[g.EXPECTED,{}]), \
                patch.object(g.socket,'create_connection'), patch.object(g,'Channel',return_value=c):
            with self.assertRaisesRegex(Stop,'end'):
                g.run(['tablet','reset'],result)
        self.assertTrue(result['sent'])
        self.assertEqual(len(c.sent),2)


if __name__ == '__main__':
    main()
