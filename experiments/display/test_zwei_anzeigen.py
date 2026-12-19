"""HG06 · Gemeinsamer Zustand, zwei Seitenmeldungen, keine Geräteverbindung."""
from copy import deepcopy
from unittest import TestCase, main
from unittest.mock import patch

import anzeige as a
import laboranzeige as live
from probe import ID, LAB, Stop
from test_anzeige import channel, simulate
from bauen import color


def paired():
    c = channel()
    c.info['currentPagePathSecondaryDevices'][0]['currentPagePath'] = '/' + a.TITLE + '.tml'
    return c


class TestBoth(TestCase):
    def test_arguments(self):
        for step in ('inspect', 'color', 'icon', 'group', 'reset'):
            self.assertEqual(live.arguments([step]), (step, False))
            self.assertEqual(live.arguments(['--both', step]), (step, True))
        for args in ([], ['--both'], ['--both','other'], ['group','--both'],
                     ['--both','group','reset'], ['--both','--both','reset']):
            with self.assertRaises(Stop):
                live.arguments(args)

    def test_profiles_separate(self):
        for both, before in ((True, live.EXPECTED), (False, live.BOTH)):
            with patch.object(live, 'installed'), patch.object(live, 'guard'), \
                    patch.object(live, 'observe', return_value=before), \
                    patch.object(live.socket, 'create_connection') as connect:
                with self.assertRaisesRegex(Stop, 'start'):
                    live.run('group', {}, both=both)
                connect.assert_not_called()

    def test_read_only(self):
        with patch.object(live, 'installed'), patch.object(live, 'guard', return_value='fake'), \
                patch.object(live, 'local'), patch.object(live, 'Channel') as factory, \
                patch.object(live.socket, 'create_connection') as connect:
            c = factory.return_value
            c.request_info.return_value = dict(paired().info, pluginId=ID)
            c.receive.return_value = None
            result = {}
            live.run('inspect', result, both=True)
            self.assertEqual(result, dict(before=live.BOTH))
            c.request_info.assert_called_once_with()
            c.send.assert_not_called()
            connect.assert_not_called()

    def test_reject_change(self):
        for case in ('primary','secondary','duplicate','device','missing','manifest','message'):
            c = paired()
            devices = c.info['currentPagePathSecondaryDevices']
            match case:
                case 'primary': c.info['currentPagePathMainDevice'] = LAB+'.tml'
                case 'secondary': devices[0]['currentPagePath'] = LAB+'.tml'
                case 'duplicate': devices.append(dict(devices[0]))
                case 'device': devices[0]['tpDeviceId'] = 'another'
                case 'missing': devices.clear()
                case 'message': c.context = {'type':'broadcast'}
            with self.assertRaises(Stop, msg=case):
                live.send_once(c, 'group', 'fake', live.BOTH,
                               lambda: None if case == 'manifest' else 'fake', {}, both=True)
            self.assertEqual(c.sent, [dict(type='pair', id=a.PLUGIN)])

    def test_no_retry_after_change(self):
        c, result = paired(), {}
        with patch.object(live, 'installed'), patch.object(live, 'guard', return_value='fake'), \
                patch.object(live, 'observe', side_effect=[live.BOTH, live.EXPECTED]), \
                patch.object(live.socket, 'create_connection'), patch.object(live, 'Channel', return_value=c):
            with self.assertRaisesRegex(Stop, 'end'):
                live.run('group', result, both=True)
        self.assertTrue(result['sent'])
        self.assertEqual(len(c.sent), 2)

    def test_two_views(self):
        buttons = a.layout()['BUTTONS'][0][:3]
        blue, teal = color('2766C7'), color('007F69')
        ring, plus = a.PLUGIN+'.ring', a.PLUGIN+'.plus'
        base = [[blue,None],[blue,ring],[blue,ring]]
        for blank in (False, True):
            phone = deepcopy(base)
            tablet = [[blue,None] for _ in buttons] if blank else deepcopy(base)
            for step, expected in [('group',[[teal,None],[blue,plus],[teal,plus]]),
                                   ('reset',base), ('color',[[teal,None],*base[1:]]),
                                   ('reset',base), ('icon',[base[0],[blue,plus],base[2]]),
                                   ('reset',base)]:
                c = paired()
                live.send_once(c, step, 'fake', live.BOTH, lambda: 'fake', {}, both=True)
                self.assertEqual(c.sent, [dict(type='pair', id=a.PLUGIN),
                                          dict(type='stateUpdate', id=a.PHASE, value=a.STEPS[step])])
                for view in (phone, tablet):
                    simulate(buttons, c.sent[1]['value'], view)
                    self.assertEqual(view, expected)


if __name__ == '__main__':
    main()
