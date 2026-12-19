"""HG08 · Beide Geräte auf A. Erfolg der Adressierung getrennt vom Versand bewerten."""
from copy import deepcopy
from unittest import TestCase, main
from unittest.mock import patch

import anzeige
import getrennt as g
import solo
from bauen import color
from probe import Stop
from test_getrennt import apply_event, fixture


def shared_channel(source):
    c = fixture('phone' if source == 'solo' else 'tablet')
    c.info['currentPagePathSecondaryDevices'][0]['currentPagePath'] = '/' + solo.TITLE + '.tml'
    return c


class SharedPage(TestCase):
    def test_profile(self):
        for args in (['solo','color'], ['--same-page','phone','icon'],
                     ['--same-page','tablet','reset'], ['--same-page','solo','group'],
                     ['--same-page','display','reset','extra'], ['--same-page']):
            with self.assertRaises(Stop):
                g.run(args,{})

    def test_read_only(self):
        with patch.object(g,'installed'), patch.object(g,'guard'), \
                patch.object(g,'observe',return_value=g.SHARED), \
                patch.object(g.socket,'create_connection') as connect:
            result = {}
            g.run(['--same-page','inspect'], result)
            self.assertEqual(result, dict(before=g.SHARED))
            connect.assert_not_called()

    def test_keep_hg07_separate(self):
        for args, pair in ((['phone','color'],g.SHARED),
                           (['--same-page','solo','color'],g.EXPECTED)):
            with patch.object(g,'installed'), patch.object(g,'guard'), \
                    patch.object(g,'observe',return_value=pair), \
                    patch.object(g.socket,'create_connection') as connect:
                with self.assertRaisesRegex(Stop,'start'):
                    g.run(args,{})
                connect.assert_not_called()

    def test_fail_closed(self):
        for source in ('solo','display'):
            for case in ('primary','secondary','device','extra','plugin','guard','context'):
                c = shared_channel(source)
                devices = c.info['currentPagePathSecondaryDevices']
                match case:
                    case 'primary': c.info['currentPagePathMainDevice'] = anzeige.TITLE+'.tml'
                    case 'secondary': devices[0]['currentPagePath'] = anzeige.TITLE+'.tml'
                    case 'device': devices[0]['tpDeviceId'] = 'another'
                    case 'extra': devices.append({})
                    case 'plugin': c.info['pluginId'] = 'other'
                    case 'context': c.context = {'type':'broadcast'}
                with self.assertRaises(Stop, msg=case):
                    g.send_once(c, source, 'color', 'fake',
                                lambda: None if case == 'guard' else 'fake',
                                dict(before=g.SHARED), shared=True)
                self.assertEqual(c.sent,[dict(type='pair',id=g.SOURCES[source].PLUGIN)])

    def test_crossed_on_same_page(self):
        blue, teal = color('2766C7'), color('007F69')
        base = [[blue,None],[blue,'ring'],[blue,'ring']]
        colored = [[teal,None],*base[1:]]
        icon = [base[0],[blue,'plus'],base[2]]
        phone, tablet = deepcopy(base), deepcopy(base)
        buttons = solo.layout()['BUTTONS'][0][:3]
        for source, step, expected in (
            ('solo','color',colored), ('display','icon',colored),
            ('solo','reset',base), ('display','reset',base),
            ('display','color',base), ('solo','icon',icon),
            ('display','reset',icon), ('solo','reset',base)):
            c = shared_channel(source)
            mod = solo if source == 'solo' else anzeige
            g.send_once(c,source,step,'fake',lambda:'fake',dict(before=g.SHARED),shared=True)
            self.assertEqual(c.sent,[dict(type='pair',id=mod.PLUGIN),
                                     dict(type='stateUpdate',id=mod.PHASE,value=anzeige.STEPS[step])])
            for view in (phone,tablet):
                apply_event(buttons,view,c.sent[1])
                self.assertEqual(view,expected)
            self.assertEqual(phone,tablet)

    def test_no_retry(self):
        c, result = shared_channel('display'), {}
        with patch.object(g,'installed'), patch.object(g,'guard',return_value='fake'), \
                patch.object(g,'observe',side_effect=[g.SHARED,g.EXPECTED]), \
                patch.object(g.socket,'create_connection'), patch.object(g,'Channel',return_value=c):
            with self.assertRaisesRegex(Stop,'end'):
                g.run(['--same-page','display','icon'],result)
        self.assertTrue(result['sent'])
        self.assertEqual(len(c.sent),2)


if __name__ == '__main__':
    main()
