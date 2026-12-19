"""HG01/HG02. TPP mit zwei festen Ereignissen, ohne Startbefehl."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
OUTPUT = HERE.parents[1] / '.build' / 'display'
OUTPUT.mkdir(parents=True, exist_ok=True)
ID = 'de.fxde84.fxhg'
NAME = 'FX HG Geraetetests'
PACKAGE = OUTPUT / 'FX-HG-r001.tpp'
PHONE_ID = ID + 'phone'
PHONE_PACKAGE = OUTPUT / 'FX-HG-Phone-r001.tpp'


def event(key, label, prefix):
    return dict(id=f'{prefix}.{key}', name=label, format=label, type='communicate',
                valueStateId='', valueType='choice', valueChoices=[])


def manifest(phone=False):
    plugin, name, device = (PHONE_ID, 'FX HG iPhone', 'iPhone') if phone else (ID, NAME, 'Tablet')
    prefix = plugin + ('.phone' if phone else '.tablet')
    category = dict(id=plugin+'.lab', name=name, events=[
        event('main', f'HG02 {device} Hauptseite', prefix),
        event('lab', f'HG02 {device} Sichtprobe', prefix)
    ], actions=[], states=[], connectors=[])
    return dict(api=10, version=1, id=plugin, name=name, categories=[category])


def build(phone=False):
    package = PHONE_PACKAGE if phone else PACKAGE
    member = 'fxhgphone/entry.tp' if phone else 'fxhg/entry.tp'
    src = (json.dumps(manifest(phone), indent=2) + '\n').encode()
    buf = BytesIO()
    with ZipFile(buf, 'w') as archive:
        entry = ZipInfo(member, (2026, 12, 16, 0, 0, 0))
        entry.create_system = 0
        archive.writestr(entry, src)
    if not package.exists():
        with package.open('xb') as f:
            f.write(buf.getvalue())
    raw = package.read_bytes()
    if raw != buf.getvalue():
        raise ValueError('archive')
    with ZipFile(BytesIO(raw)) as archive:
        if archive.namelist() != [member] or archive.read(member) != src:
            raise ValueError('members')
    return dict(api=10, version=1, members=[member], autoStart=False,
                events=2, sha256=sha256(raw).hexdigest(), manifestSha256=sha256(src).hexdigest())


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--phone', action='store_true')
    print(json.dumps(build(parser.parse_args().phone)))
