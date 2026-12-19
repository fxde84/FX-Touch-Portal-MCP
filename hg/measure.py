"""Passiver Fokusvergleich mit optionaler Zählung von Zeigerbewegungen."""
import ctypes
from ctypes import wintypes as win
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'hintergrund'))
from fokus import measure, reader


def pointer_reader():
    position = ctypes.WinDLL('user32').GetCursorPos
    position.argtypes = [ctypes.POINTER(win.POINT)]
    position.restype = win.BOOL

    def current():
        point = win.POINT()
        if position(ctypes.byref(point)):
            return point.x, point.y
        return None

    return current


class Motion:
    """Nur benachbarte gültige Messungen im laufenden Aufruf vergleichen."""
    def __init__(self, read):
        self.read = read
        self.previous = None
        self.stats = dict(samples=0, missing=0, comparisons=0, changed=0)

    def sample(self):
        current = self.read()
        self.stats['samples'] += 1
        if current is None:
            self.stats['missing'] += 1
        elif self.previous is not None:
            self.stats['comparisons'] += 1
            self.stats['changed'] += int(self.previous != current)
        self.previous = current


def main(args):
    mouse = args[:1] == ['--mouse']
    if mouse:
        args = args[1:]
    if args in (['--read'], ['--connections']):
        program = 'probe.py'
    elif args in (['--send-main'], ['--send-lab'], ['--send-phone-main'], ['--send-phone-lab']):
        program = 'switch.py'
    else:
        raise ValueError
    cmd = [sys.executable, '-B', str(HERE/program), *args]
    motion = Motion(pointer_reader()) if mouse else None
    stats, code, output = measure(reader(), cmd, 22, .75,
                                  on_running=motion.sample if mouse else None)
    report = dict(windows=stats, result=json.loads(output))
    if mouse:
        report['motion'] = motion.stats
    print(json.dumps(report))
    return code or int(not stats['stable'])


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception:
        print('{"error":"measurement-unavailable"}')
        sys.exit(2)
