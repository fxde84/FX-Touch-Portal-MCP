"""HG07/HG08 · Eine lokale Messung mit passivem Fokusvergleich."""
import json
import sys

from getrennt import Stop, parse, profile
from measure import HERE, measure, reader

if __name__ == '__main__':
    try:
        shared, args = profile(sys.argv[1:])
        target, step = parse(args, shared=shared)
    except Stop:
        raise SystemExit(2)
    cmd = [sys.executable, '-B', str(HERE/'getrennt.py'), *sys.argv[1:]]
    windows, code, output = measure(reader(), cmd, 24, .75)
    print(json.dumps(dict(profile='HG08' if shared else 'HG07', target=target, step=step, windows=windows,
                          result=json.loads(output) if output else None)))
    sys.exit(code or int(not windows['stable']))
