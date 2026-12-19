"""HG05/HG06 · Einzelmessung ohne Fenstersteuerung oder Eingabeaufzeichnung."""
import json
import sys

from laboranzeige import Stop, arguments
from measure import HERE, measure, reader

if __name__ == '__main__':
    try:
        step, both = arguments(sys.argv[1:])
    except Stop:
        raise SystemExit(2)
    cmd = [sys.executable, '-B', str(HERE/'laboranzeige.py'), *sys.argv[1:]]
    windows, code, output = measure(reader(), cmd, 24, .75)
    report = dict(step=step, windows=windows, result=json.loads(output) if output else None)
    if both:
        report['profile'] = 'HG06'
    print(json.dumps(report))
    sys.exit(code or int(not windows['stable']))
