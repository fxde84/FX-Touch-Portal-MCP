"""BG-L01 und MCP-L01 · passiver Vergleich ohne Fenstersteuerung oder Eingabeaufzeichnung."""
import argparse
import ctypes
from ctypes import wintypes as win
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import time


class GuiInfo(ctypes.Structure):
    _fields_ = [('size', win.DWORD), ('flags', win.DWORD),
                ('active', win.HWND), ('focus', win.HWND),
                ('unused', win.HWND * 4), ('unused_rect', win.RECT)]


def reader():
    info = ctypes.WinDLL("user32").GetGUIThreadInfo
    info.argtypes = [win.DWORD, ctypes.POINTER(GuiInfo)]
    info.restype = win.BOOL

    def current():
        data = GuiInfo(ctypes.sizeof(GuiInfo))
        if not info(0, ctypes.byref(data)) or not data.active or not data.focus:
            return None
        return data.active, data.focus

    return current


class Samples:
    def __init__(self, first):
        self.first = first
        self.last = None
        self.stats = dict(samples=0, missing=0, otherActive=0, otherFocus=0, maxGapMs=0)

    def add(self, current, now):
        data = self.stats
        data['samples'] += 1
        if self.last is not None:
            data['maxGapMs'] = max(data['maxGapMs'], round((now - self.last) * 1000, 1))
        self.last = now
        if not current:
            data['missing'] += 1
        else:
            data['otherActive'] += int(current[0] != self.first[0])
            data['otherFocus'] += int(current[1] != self.first[1])

    def stable(self):
        d = self.stats
        return (d['samples'] >= 2 and d['maxGapMs'] <= 100
                and not (d['missing'] or d['otherActive'] or d['otherFocus']))


class Comparison:
    """Eine Referenz für alle Phasen. Nur Anzahlen und relative Zeiten verlassen den Prozess."""
    def __init__(self, baseline, start):
        self.overall = Samples(baseline)
        self.phases = {key: Samples(baseline) for key in ('before', 'during', 'after')}
        self.start = start
        self.was_other = False
        self.intervals = 0
        self.first_ms = self.last_ms = None

    def add(self, phase, current, now):
        self.overall.add(current, now)
        self.phases[phase].add(current, now)
        if current:
            other = current[1] != self.overall.first[1]
            if other:
                self.intervals += int(not self.was_other)
                self.last_ms = round((now - self.start) * 1000)
                if self.first_ms is None:
                    self.first_ms = self.last_ms
            self.was_other = other

    def result(self):
        return dict(phases={name: data.stats for name, data in self.phases.items()},
                    focusDeviationIntervals=self.intervals,
                    firstOtherFocusMs=self.first_ms, lastOtherFocusMs=self.last_ms)


def measure(read, cmd, timeout, control_seconds=0, *, on_running=None):
    baseline = read()
    if not baseline:
        raise RuntimeError('no baseline')
    start = time.monotonic()
    stamp = datetime.now(timezone.utc).isoformat(timespec='milliseconds')
    comparison = Comparison(baseline, start)
    samples = comparison.overall

    def control(phase):
        until = time.monotonic() + control_seconds
        while time.monotonic() < until:
            comparison.add(phase, read(), time.monotonic())
            time.sleep(0.02)

    comparison.add('before' if control_seconds else 'during', baseline, start)
    control('before')
    launch = time.monotonic()
    if control_seconds:
        comparison.add('during', read(), launch)
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW) as child:
        try:
            while child.poll() is None:
                if time.monotonic() - launch > timeout:
                    raise TimeoutError
                comparison.add('during', read(), time.monotonic())
                if on_running is not None:
                    on_running()
                time.sleep(0.02)
            time.sleep(0.02)
            comparison.add('during', read(), time.monotonic())
            output = child.stdout.read(4096)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
    stats = dict(sampleStart=stamp)
    if control_seconds:
        control('after')
        stats.update(comparison.result())
    stats.update(durationMs=round((samples.last - start) * 1000), **samples.stats, stable=samples.stable())
    return stats, child.returncode, output


def verify(cmd):
    if not __debug__:
        raise RuntimeError
    for extra, delay, stable in [((1, 2), 0.02, True), ((3, 2), 0.02, False),
                                 ((1, 4), 0.02, False), (None, 0.02, False),
                                 ((1, 2), 0.12, False)]:
        samples = Samples((1, 2))
        samples.add((1, 2), 0)
        samples.add(extra, delay)
        assert samples.stable() == stable
    try:
        measure(lambda: None, [], 0)
    except RuntimeError as err:
        assert str(err) == 'no baseline'
    else:
        raise AssertionError
    stats, code, output = measure(lambda: (1, 2), cmd + ['--check'], 12)
    assert code == 0 and output.strip() == b'5' and stats['samples'] > 1
    trial = Comparison((1, 2), 0)
    for i, (phase, focus) in enumerate([('before', 2), ('before', 3), ('during', 3),
                                         ('during', 2), ('after', 4), ('after', 2)]):
        trial.add(phase, (1, focus), i * 0.02)
    result = trial.result()
    assert not trial.overall.stable() and result['focusDeviationIntervals'] == 2
    assert (result['firstOtherFocusMs'], result['lastOtherFocusMs']) == (20, 80)
    assert all(v['otherFocus'] == 1 for v in result['phases'].values())
    clean, code, _ = measure(lambda: (1, 2), ['node', '--version'], 5, 0.08)
    assert code == 0 and clean['stable'] and clean['focusDeviationIntervals'] == 0
    assert clean['samples'] == sum(v['samples'] for v in clean['phases'].values())
    assert all(v['samples'] > 0 for v in clean['phases'].values())
    print('6 Fokusfälle, 2 Phasenprüfungen und 5 isolierte Serienprüfungen bestanden.')


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    for name in ('check', 'ready', 'live', 'mcp-live'):
        mode.add_argument('--' + name, action='store_true')
    args = parser.parse_args()
    cmd = ['node', str(Path(__file__).with_name('serie.cjs'))]
    if args.check:
        verify(cmd)
        return
    read = reader()
    if args.ready:
        print(json.dumps({'available': bool(read())}))
        return
    if args.mcp_live:
        cmd = ['node', str(Path(__file__).with_name('mcp-serie.cjs')), '--live-rundlauf']
    else:
        cmd.append('--live')
    time.sleep(10)  # Vorlauf zum Platzieren des Eingabefokus
    stats, code, output = measure(read, cmd, 65, 0 if args.live else 4)
    series = json.loads(output) if output else None
    print(json.dumps({'windows': stats, 'series': series}))
    if code or not stats['stable'] or not series or not series['completed']:
        raise SystemExit(1)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        print('Messung nicht auswertbar.')
        raise SystemExit(2)
