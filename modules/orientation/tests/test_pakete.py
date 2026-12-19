"""Archivkontrollen und Übergabe der eingebetteten Testinhalte an den Offline-Browser."""
import _pages
import json
from pakete import OUTPUT, HERE, inspect_package, package, compact


def extract():
    urls = {}
    for kind, keys in [('Nativ', ['hoch', 'quer']), ('Web', ['web'])]:
        raw = (OUTPUT / f'FX-Drehung-{kind}-r001.tpz2').read_bytes()
        pages = inspect_package(raw, keys)
        for key, obj in zip(keys, pages):
            urls[key] = obj['BUTTONS'][obj['KEY_ROWS']-1][0]['kWvU']
        if kind == 'Nativ':
            pages[0]['BUTTONS'][4][1]['A'][0]['KEY_PAGE_NAME'] = 'fremd.tml'
        else:
            pages[0]['BUTTONS'][0][0]['kWvU'] = 'about:blank'
        data = dict(pages=[compact(p) for p in pages], flows=[], values=[])
        try:
            inspect_package(package([('version.json', dict(version=2)), ('data.json', data)]), keys)
        except ValueError:
            continue
        raise AssertionError('Manipuliertes Paket angenommen')
    return urls


if __name__ == '__main__':
    print(json.dumps(extract()))
