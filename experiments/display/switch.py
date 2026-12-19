"""HG02. Ein manuell geprüftes Testereignis, keine automatische Wiederholung."""
from hashlib import sha256
import json
import secrets
from pathlib import Path
import sys
import time

from paket import HERE
from probe import EVENTS, LAB, Stop, check, installed, local, navigate, read, tablet_id

STAMP = HERE.parents[1]/'.build'/'hg-r001-review.json'
PHONE_STAMP = STAMP.with_name('hg-phone-r001-review.json')
TTL = 1800


def digest(root, phone=False):
    # Nur eine lokale Änderungsprüfung. Die Bindung wird zuvor im Editor geprüft.
    h = sha256()
    for path in [root/'events.dat', root/'flows.dat', root/'pages'/(LAB+'.tml'),
                 root/'pages'/'(main).tml',
                 root/'plugins'/('fxhgphone' if phone else 'fxhg')/'entry.tp']:
        h.update(sha256(path.read_bytes()).digest())
    return h.hexdigest()


def identity(value, salt):
    check(isinstance(value, str) and 0 < len(value) <= 128 and value.strip() == value
          and value.isprintable(), 'primary-id')
    return sha256((salt + value).encode()).hexdigest()


def approve(root, target, file=STAMP, primary=None):
    check(target in EVENTS, 'route')
    doc = dict(checked=time.time(), target=target, digest=digest(root, primary is not None))
    if primary is not None:
        check(primary != tablet_id(root), 'tablet')
        doc['salt'] = secrets.token_hex(16)
        doc['primary'] = identity(primary, doc['salt'])
    file.parent.mkdir(exist_ok=True)
    with file.open('x', encoding='utf-8') as out:
        json.dump(doc, out)


def consume(root, target, file=STAMP, phone=False):
    check(file.is_file(), 'no-review')
    # Einmalig beanspruchen, auch nach Fehler oder Abbruch nicht erneut senden.
    claimed = file.with_suffix('.used')
    file.replace(claimed)
    doc = json.loads(claimed.read_text(encoding='utf-8'))
    check(doc['target'] == target and target in EVENTS, 'wrong-review')
    check(0 <= time.time()-doc['checked'] < TTL, 'review-expired')
    check(('primary' in doc) == phone, 'wrong-device')
    check(doc['digest'] == digest(root, phone), 'review-changed')
    return doc


def dispatch(arg, result):
    modes = {f'--{mode}-{device}{key}': (mode, key, bool(device)) for key in EVENTS
             for mode in ('review','send') for device in ('', 'phone-')}
    check(arg in modes, 'mode')
    mode, target, phone = modes[arg]
    root = installed(phone)
    stamp = PHONE_STAMP if phone else STAMP
    if mode == 'review':
        approve(root, target, stamp, input() if phone else None)
        result['reviewed'] = target
        return
    doc = consume(root, target, stamp, phone)

    def connect():
        return local(phone)

    def matches(value):
        return bool(value) and identity(value, doc['salt']) == doc['primary']

    before = read(connect, phone)
    result['before'] = before.public()

    def unchanged(device):
        return device == tablet_id(root) and doc['digest'] == digest(root, phone)

    navigate(connect, before, target, unchanged, result,
             primary_matches=matches if phone else None)
    result['verified'] = True


if __name__ == '__main__':
    result = dict(attempted=False, broadcast=False, verified=False)
    try:
        check(len(sys.argv) == 2, 'arguments')
        dispatch(sys.argv[1], result)
    except Stop as exc:
        result['error'] = str(exc)
    except Exception:
        result['error'] = 'unavailable'
    print(json.dumps(result))
    sys.exit(int('error' in result))
