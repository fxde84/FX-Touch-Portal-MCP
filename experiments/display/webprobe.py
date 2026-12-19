"""HG09 · Korrigierte WebView-Vorlage für die vorhandene Laborseite."""
import json
from ansichten import uri
from standardtaste import page, standardtaste
from werkbank import OUTPUT, HERE, archive, write

TITLE = 'FX Webprobe r001'
PAGE = OUTPUT/'FX-Webprobe-r002.tpz2'


def layout():
    obj = page()
    obj.update(KEY_ID='fxlabweb01', KEY_TITLE=TITLE, BTN_MARGIN=3)
    row = obj['BUTTONS'][0]
    web = standardtaste('hg09web', '', background='182D44')
    # 4.7 Build 2 nach manueller Wahl von WebView im Editor. kCT=3 war Dial.
    web.update(COLS=2, kCT=6, kWvU=uri('base'), kWvZ=1, kWvKA=0, kWvRB=0)
    row[:3] = [web, {}, standardtaste('hg09ref', 'HG09', background='344960')]
    return obj


def build():
    return write(PAGE, archive(layout()))


if __name__ == '__main__':
    print(json.dumps(build()))
