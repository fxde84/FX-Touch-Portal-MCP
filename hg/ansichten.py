"""HG09 · Feste lokale HTML-Anzeigen. Kein Server, keine Eingabe, keine Geräte-IDs."""
from base64 import b64encode

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'seitenlabor'/'testseite'))
from standardtaste import READY, DOWN, PAPER

SHORT = 'data:text/html,%3Cbody%20bgcolor%3Dorange%3E%3Ch1%3EOK'

VIEWS = {
    'base': ('base', 'base'),
    'a-color': ('color', 'base'),
    'b-icon': ('base', 'icon'),
    'cross': ('color', 'icon'),
    'b-color': ('base', 'color'),
    'a-icon': ('icon', 'base'),
    'reverse': ('icon', 'color'),
}


def markup(step):
    a, b = VIEWS[step]
    return (
        '<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1">'
        '<style>'
        f'body{{margin:0;background:#{PAPER};color:white;font:bold 20vmin sans-serif}}'
        'main{display:flex;height:100vh;gap:3vmin}'
        '#a{display:none}@supports(-webkit-touch-callout:none){#a{display:flex}#b{display:none}}'
        f'section{{background:#{READY};border-radius:9vmin;flex:1;display:grid;place-items:center}}'
        f'.color section:first-child{{background:#{DOWN}}}'
        'i{height:42vmin;width:42vmin;border:7vmin solid;border-radius:50%}'
        '.icon i{height:56vmin;width:56vmin;border:0;border-radius:0;'
        'background:linear-gradient(white,white) center/100% 24% no-repeat,'
        'linear-gradient(white,white) center/24% 100% no-repeat}'
        '</style>'
        f'<main id=a class={a}><section>A</section><section><i></i></section></main>'
        f'<main id=b class={b}><section>B</section><section><i></i></section></main>'
    )


def uri(step):
    return 'data:text/html;base64,' + b64encode(markup(step).encode('ascii')).decode('ascii')
