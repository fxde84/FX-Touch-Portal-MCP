"""Fensterlose HG03/HG04-Einzelmessung. Keine Texteingaben oder Fenstertitel."""
import json
import sys

from measure import HERE, measure, reader

if __name__ == '__main__':
    if len(sys.argv) != 2 or sys.argv[1] not in ('create', 'edit', 'inspect', 'change', 'reset'):
        raise SystemExit(2)
    step = sys.argv[1]
    script = 'werkbank.py' if step in ('create', 'edit') else 'labortext.py'
    windows, code, output = measure(reader(), [sys.executable, '-B', str(HERE/script), step], 24, .75)
    print(json.dumps(dict(step=step, windows=windows, result=json.loads(output) if output else None)))
    sys.exit(code or int(not windows['stable']))
