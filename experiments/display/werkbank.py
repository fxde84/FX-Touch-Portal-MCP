"""HG03 · Zwei feste Bearbeitungsschritte im Projekt, ohne Touch-Portal-Zugriff."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
OUTPUT = HERE.parents[1] / '.build' / 'display'
OUTPUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE.parent/'page-lab'/'testseite'))
from bauen import color, compact
from standardtaste import feedback, page, standardtaste

PLUGIN = 'de.fxde84.fxhgtext'
STATE = PLUGIN + '.label'
TITLE = 'FX Werkbank r001'
MEMBER = 'fxhgtext/entry.tp'
START = HERE.parents[1]/'.build'/'FX-Werkbank-Entwurf.tpz2'
FINAL = OUTPUT/'FX-Werkbank-r001.tpz2'
MODULE = OUTPUT/'FX-HG-Text-r001.tpp'


def manifest():
    state = dict(id=STATE, type='text', desc='HG04 Labortext', default='Bereit')
    group = dict(id=PLUGIN+'.lab', name='FX HG Text', states=[state],
                 events=[], actions=[], connectors=[])
    return dict(api=10, version=1, id=PLUGIN, name='FX HG Text', categories=[group])


def initial():
    draft = page()
    grid = draft['BUTTONS']
    grid[0][1] = {}
    grid[0][0] = standardtaste('ed01left', 'Alt', *feedback('Alt'))
    draft.update(KEY_ID='fxlabedit01', KEY_TITLE=TITLE, BTN_MARGIN=5)
    return draft


def edit(draft):
    if compact(draft) != compact(initial()):
        raise ValueError('Unbekannter Ausgangsstand')
    draft.update(BTN_MARGIN=3, BG=color('132A3C'))
    row = draft['BUTTONS'][0]
    row[0].update(T='Neu', A=list(feedback('Neu')))
    # Wie W-L01. Keine Druckaktion, die den Laufzeittext überschreiben könnte.
    row[1] = standardtaste('ed01text', '–', background='182D44')
    row[1].update(TC=color('65F3D0'), E=[dict(KEY_TYPE='AUTO_UPDATE_EVENT',
                  kIEn=True, kTxt='${value:' + STATE + '}')])
    row[2] = standardtaste('ed01right', 'Test', *feedback('Test'))
    return draft


def package(entries):
    buf = BytesIO()
    with ZipFile(buf, 'w') as archive:
        for name, obj in entries:
            entry = ZipInfo(name, (2026, 12, 16, 0, 0, 0))
            entry.create_system = 0
            archive.writestr(entry, compact(obj).encode('utf-8'))
    return buf.getvalue()


def archive(obj):
    return package([('version.json', dict(version=2)),
                    ('data.json', dict(pages=[compact(obj)], values=[], flows=[]))])


def verify(raw, expected):
    # Bytegenauer Vertrag vor der Dekomprimierung sperrt auch zusätzliche Einträge.
    if raw != expected:
        raise ValueError('Abweichendes Archiv')
    with ZipFile(BytesIO(raw)) as z:
        if z.testzip() is not None:
            raise ValueError('CRC')
        if z.namelist() == [MEMBER]:
            return json.loads(z.read(MEMBER))
        return json.loads(json.loads(z.read('data.json'))['pages'][0])


def read(path, expected):
    if path.is_symlink() or path.stat().st_size != len(expected):
        raise ValueError('Datei')
    return verify(path.read_bytes(), expected)


def write(path, payload):
    path.parent.mkdir(exist_ok=True)
    if not path.exists():
        with path.open('xb') as f:
            f.write(payload)
    read(path, payload)
    return dict(bytes=len(payload), sha256=sha256(payload).hexdigest())


def build(mode):
    if mode == 'create':
        return dict(draft=write(START, archive(initial())))
    if mode == 'edit':
        obj = edit(read(START, archive(initial())))
        return dict(page=write(FINAL, archive(obj)), plugin=write(MODULE, package([(MEMBER, manifest())])))
    raise ValueError('Unbekannter Schritt')


if __name__ == '__main__':
    if sys.argv[1:] not in (['create'], ['edit']):
        raise SystemExit(2)
    print(json.dumps(build(sys.argv[1])))
