"""HG09 · Prüfung der lokalen Daten und des Seitenarchivs ohne Installation."""
from base64 import b64decode
from html.parser import HTMLParser
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch
from zipfile import ZipFile

import ansichten as v
import webprobe as w
import webstand as live
from probe import ID, Stop
from werkbank import read, archive


class Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


class TestWeb(TestCase):
    def test_stored(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            path = root/'pages'/(w.TITLE+'.tml')
            path.parent.mkdir()
            obj = w.layout()
            field = obj['BUTTONS'][0][0]
            for value, label in ((v.uri('base'),'base'), (v.SHORT,'short'),
                                 (v.SHORT+' ','other'), ('unknown','other')):
                field['kWvU'] = value
                path.write_text(json.dumps(obj),encoding='utf8')
                self.assertEqual(live.stored(root),dict(start=label))
            field.update(kCT=3,kWvU=v.SHORT)
            path.write_text(json.dumps(obj),encoding='utf8')
            with self.assertRaisesRegex(Stop,'not-webview'):
                live.stored(root)

    def test_read(self):
        device = dict(currentPagePath='/'+w.TITLE+'.tml',tpDeviceId='fake')
        info = dict(type='info',pluginId=ID,pluginVersion=1,
                    currentPagePathMainDevice=w.TITLE+'.tml',
                    currentPagePathSecondaryDevices=[device])
        with patch.object(live,'installed'), patch.object(live,'tablet_id',return_value='fake'), \
                patch.object(live,'local'), patch.object(live,'Channel') as factory:
            channel = factory.return_value
            channel.request_info.return_value = info
            channel.receive.return_value = None
            self.assertEqual(live.inspect(), dict(primary='web',secondary='web'))
            channel.request_info.assert_called_once_with()
            channel.send.assert_not_called()
        with self.assertRaises(Stop):
            live.snapshot(info,'other')
        info['currentPagePathSecondaryDevices'].append(dict(device))
        with self.assertRaises(Stop):
            live.snapshot(info,'fake')

    def test_fixed(self):
        self.assertEqual(len(set(map(v.uri, v.VIEWS))), 7)
        for key in ('https://example.invalid','file','other',''):
            with self.assertRaises(KeyError):
                v.uri(key)

    def test_no_external_content(self):
        for step, (a, b) in v.VIEWS.items():
            url = v.uri(step)
            self.assertLess(len(url), 1536)
            prefix, payload = url.split(',', 1)
            self.assertEqual(prefix, 'data:text/html;base64')
            html = b64decode(payload, validate=True).decode('ascii')
            self.assertEqual(html, v.markup(step))
            self.assertNotRegex(html.lower(), r'url\s*\(|@import|://|javascript:|\$\{')
            parser = Tags()
            parser.feed(html)
            self.assertEqual(parser.tags, [
                ('meta',{'name':'viewport','content':'width=device-width,initial-scale=1'}),
                ('style',{}), ('main',{'id':'a','class':a}), ('section',{}), ('section',{}),
                ('i',{}), ('main',{'id':'b','class':b}), ('section',{}), ('section',{}), ('i',{})])

    def test_two_branches(self):
        sequence = ['base','a-color','cross','b-icon','base','b-color','reverse','a-icon','base']
        self.assertEqual([v.VIEWS[s] for s in sequence], [
            ('base','base'), ('color','base'), ('color','icon'), ('base','icon'),
            ('base','base'), ('base','color'), ('icon','color'), ('icon','base'), ('base','base')])

    def test_archive(self):
        with TemporaryDirectory() as folder, patch.object(w,'PAGE',Path(folder)/'probe.tpz2'):
            self.assertEqual(w.build(),w.build())
            with ZipFile(w.PAGE) as z:
                self.assertEqual(z.namelist(), ['version.json','data.json'])
                data = json.loads(z.read('data.json'))
                self.assertEqual([data['values'],data['flows']], [[],[]])
                self.assertEqual(len(data['pages']),1)
            obj = read(w.PAGE,archive(w.layout()))
            web, ref = [b for row in obj['BUTTONS'] for b in row if b]
            self.assertEqual((web['kCT'],web['COLS'],web['kWvU']), (6,2,v.uri('base')))
            web['kCT'] = 3
            with self.assertRaises(ValueError):
                read(w.PAGE,archive(obj))
            self.assertEqual((ref['kCT'],ref['T']), (1,'HG09'))
            for b in (web, ref):
                self.assertFalse(b['A'] or b['C'] or b['E'] or b.get('HA'))
            w.PAGE.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                w.build()
            self.assertEqual(w.PAGE.read_bytes(),b'changed')


if __name__ == '__main__':
    main()
