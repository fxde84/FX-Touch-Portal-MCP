"""Reine Auswertung einer kontrollierten W03→Main-Beobachtung.

Die Eingaben sind bereits dekodierte Nachrichten einer synthetisch geprüften
Kopplung. Der Aufrufer liefert die unabhängige Primärreferenz, die gemessene
Fensterdauer und gegebenenfalls eine Unterbrechung. Hier erfolgt keine
Kopplungs-, Geräte- oder Installationsprüfung. Nur das Ergebnis der Vergleiche
verlässt die Funktion; die Eingaben werden weder gespeichert noch verändert.
"""

from dataclasses import dataclass, field


_MISSING = object()
MAX_SECONDARY = 8
# Wie beim bisherigen W03-Leser verbraucht die initiale info einen der
# insgesamt 16 Nachrichtenplätze. Hier wird nur die nachfolgende Folge geprüft.
MAX_MESSAGES = 15
MAX_OBSERVATION_MS = 30_000
_PAGES = {}
for _title, _alias in (('(main)', 'main'), ('FX W03 Seitenprobe', 'lab')):
    _PAGES[_title] = (_alias, 'title')
    _PAGES[_title + '.tml'] = (_alias, 'file-name')
    _PAGES['/' + _title + '.tml'] = (_alias, 'slash-file-name')
    _PAGES['\\' + _title + '.tml'] = (_alias, 'backslash-file-name')


def _is_text(value):
    return type(value) is str and bool(value)


def _is_literal(value, expected):
    return type(value) is str and value == expected


def _page(value):
    if value is _MISSING or value is None or (type(value) is str and not value):
        return {'alias': 'unknown', 'form': 'unknown', 'status': 'missing'}
    if not _is_text(value):
        return {'alias': 'unknown', 'form': 'unknown', 'status': 'invalid'}
    alias, form = _PAGES.get(value, ('other', 'other'))
    return {'alias': alias, 'form': form,
            'status': 'other' if alias == 'other' else 'known'}


def _compare_exact(left, right):
    if not (_is_text(left) and _is_text(right)):
        return 'unavailable'
    return 'equal' if left == right else 'different'


def _compare_alias(left, right):
    if left['status'] != 'known' or right['status'] != 'known':
        return 'unavailable'
    return 'equal' if left['alias'] == right['alias'] else 'different'


def _usable_id(value):
    # Dieselbe Inhaltsgrenze wie im bisherigen W03-Feldvergleich.
    if (type(value) is str and 0 < len(value) <= 128 and
            value.strip() == value and value.isprintable()):
        return value
    return None


def _id_status(value):
    if value is _MISSING or value is None:
        return 'missing'
    return 'valid' if _usable_id(value) is not None else 'invalid'


@dataclass(frozen=True)
class _Secondary:
    status: str
    count: int | None = None
    issues: tuple[str, ...] = ()
    # Auch interne Darstellungen dürfen die Vergleichswerte nicht ausgeben.
    observed_ids: tuple[str, ...] = field(default=(), repr=False)
    paths: dict[str, str] | None = field(default=None, repr=False)

    def summary(self):
        return {'status': self.status, 'count': self.count, 'issues': list(self.issues)}


def _secondary_list(value):
    if value is _MISSING:
        return _Secondary('missing')
    if value is None:
        return _Secondary('null')
    if type(value) is not list:
        return _Secondary('invalid-structure')
    count = len(value)
    if count > MAX_SECONDARY:
        return _Secondary('over-limit', count)

    ids = []
    paths = {}
    issues = set()
    for entry in value:
        if type(entry) is not dict:
            issues.add('invalid-entry')
            continue
        device = _usable_id(entry.get('tpDeviceId'))
        path = entry.get('currentPagePath')
        if device is None:
            issues.add('invalid-id')
        else:
            ids.append(device)
        if not _is_text(path):
            issues.add('invalid-path')
        elif device is not None:
            paths[device] = path
    if len(set(ids)) != len(ids):
        issues.add('duplicate-id')
    if issues:
        return _Secondary('invalid-entries', count, tuple(sorted(issues)), tuple(ids))
    return _Secondary('valid' if count else 'empty', count, (), tuple(ids), paths)


@dataclass(frozen=True)
class _Info:
    status: str
    path: object = field(repr=False)
    secondary: _Secondary

    def summary(self):
        return {'status': self.status, 'mainPage': _page(self.path),
                'secondary': self.secondary.summary()}


def _info(message):
    if message is None or message is _MISSING:
        return _Info('missing', _MISSING, _Secondary('unavailable'))
    # Die Transportprüfung bleibt Aufgabe des bestehenden Lesers. Wie dort
    # wird ein fehlender Status akzeptiert; ein ausdrücklich anderer nicht.
    if (type(message) is not dict or not _is_literal(message.get('type'), 'info') or
            not _is_literal(message.get('status', 'paired'), 'paired')):
        return _Info('invalid', _MISSING, _Secondary('unavailable'))
    return _Info('accepted', message.get('currentPagePathMainDevice', _MISSING),
                 _secondary_list(message.get('currentPagePathSecondaryDevices', _MISSING)))


def _compare_secondary(before, after):
    if before.paths is None or after.paths is None:
        return {'status': 'unavailable', 'ids': 'unavailable',
                'sharedPaths': 'unavailable', 'sharedCount': None, 'changedPathCount': None}
    previous, current = before.paths, after.paths
    shared = previous.keys() & current.keys()
    changed = sum(previous[device] != current[device] for device in shared)
    same_ids = previous.keys() == current.keys()
    if same_ids:
        status = 'changed-paths' if changed else 'unchanged'
    else:
        status = 'changed-ids-and-paths' if changed else 'changed-ids'
    return {'status': status, 'ids': 'equal' if same_ids else 'different',
            'sharedPaths': ('different' if changed else 'equal') if shared or same_ids else 'unavailable',
            'sharedCount': len(shared), 'changedPathCount': changed}


def _secondary_match(device, secondary):
    if device is None:
        return 'unavailable'
    matches = secondary.observed_ids.count(device)
    if matches > 1:
        return 'duplicate-match'
    if secondary.paths is None:
        return 'unavailable'
    return 'matched' if matches == 1 else 'no-match'


def _reference_conflict(reference, secondary):
    if reference is None:
        return 'unavailable'
    if reference in secondary.observed_ids:
        return 'conflict'
    return 'clear' if secondary.paths is not None else 'unavailable'


def _primary_association(reference_status, comparison, conflicts, secondary_comparison):
    if 'conflict' in conflicts:
        return 'primary-secondary-conflict'
    if reference_status != 'valid':
        return 'reference-' + reference_status
    if comparison == 'unavailable':
        return 'device-id-unavailable'
    if comparison == 'different':
        return 'reference-mismatch'
    if 'unavailable' in conflicts:
        return 'secondary-context-unavailable'
    if secondary_comparison != 'unchanged':
        return 'secondary-context-changed'
    return 'confirmed'


def _change(message, before, after, primary_reference, reference_status,
            conflicts, secondary_comparison):
    previous = message.get('previousPageName', _MISSING)
    target = message.get('pageName', _MISSING)
    # Die exakte Stringgleichheit und der bekannte Alias sind unabhängige Aussagen.
    previous_page, target_page = _page(previous), _page(target)
    raw_device = message.get('deviceId', _MISSING)
    device = _usable_id(raw_device)
    primary_comparison = _compare_exact(device, primary_reference)
    return {
        'previousPage': previous_page, 'page': target_page,
        'previousVsBefore': {'exact': _compare_exact(previous, before.path),
                             'alias': _compare_alias(previous_page, _page(before.path))},
        'pageVsAfter': {'exact': _compare_exact(target, after.path),
                        'alias': _compare_alias(target_page, _page(after.path))},
        'deviceIdStatus': _id_status(raw_device),
        'secondaryMatchBefore': _secondary_match(device, before.secondary),
        'secondaryMatchAfter': _secondary_match(device, after.secondary),
        'primaryComparison': primary_comparison,
        'primaryAssociation': _primary_association(reference_status, primary_comparison,
                                                  conflicts, secondary_comparison),
    }


def _sequence(messages):
    if messages is None or messages is _MISSING:
        return 'missing', None, [], 0, 0
    if type(messages) is not list:
        return 'invalid', None, [], 0, 0
    count = len(messages)
    if count > MAX_MESSAGES:
        return 'over-limit', count, [], 0, 0
    changes = []
    unexpected = closed = 0
    for message in messages:
        if type(message) is dict:
            kind = message.get('type')
            if _is_literal(kind, 'closePlugin'):
                closed += 1
                continue
            if _is_literal(kind, 'broadcast') and _is_literal(message.get('event'), 'pageChange'):
                changes.append(message)
                continue
        unexpected += 1
    return 'accepted', count, changes, unexpected, closed


def _window(elapsed_ms):
    if elapsed_ms is None:
        return 'missing'
    if type(elapsed_ms) is not int or elapsed_ms < 0:
        return 'invalid'
    return 'over-limit' if elapsed_ms > MAX_OBSERVATION_MS else 'valid'


def evaluate(before_info, broadcasts, after_info, *, elapsed_ms=None,
             interrupted=False, primary_reference=None):
    """Beobachtungsfenster mit höchstens 15 Nachrichten und zwei info auswerten.

    Positiv ist die Gesamtzuordnung nur für exakt einen bekannten lab→main
    Wechsel mit beiden exakten Infopfadvergleichen, gültigem Zeitfenster,
    stabilen Nebenlisten und konfliktfreier unabhängiger Primärreferenz.
    Einzelfelder bleiben bei einem nicht bestätigten Gesamtergebnis erhalten.
    """
    before, after = _info(before_info), _info(after_info)
    secondary = _compare_secondary(before.secondary, after.secondary)
    reference = _usable_id(primary_reference)
    reference_status = _id_status(primary_reference)
    conflicts = (_reference_conflict(reference, before.secondary),
                 _reference_conflict(reference, after.secondary))
    sequence_status, count, messages, unexpected, closed = _sequence(broadcasts)
    changes = [_change(message, before, after, reference, reference_status, conflicts,
                       secondary['status']) for message in messages]
    window = _window(elapsed_ms)
    interruption = ('invalid' if type(interrupted) is not bool else
                    'interrupted' if interrupted or closed else 'clear')

    reasons = []
    if before.status != 'accepted':
        reasons.append('before-info-' + before.status)
    if after.status != 'accepted':
        reasons.append('after-info-' + after.status)
    if window != 'valid':
        reasons.append('window-' + window)
    if interruption != 'clear':
        reasons.append('observation-' + interruption)
    if sequence_status != 'accepted':
        reasons.append('broadcasts-' + sequence_status)
    elif len(changes) != 1:
        reasons.append('missing-change' if not changes else 'multiple-changes')
    if unexpected:
        reasons.append('unexpected-messages')
    if secondary['status'] != 'unchanged':
        reasons.append('secondary-' + secondary['status'])
    if _page(before.path)['alias'] != 'lab' or _page(after.path)['alias'] != 'main':
        reasons.append('expected-info-route-unconfirmed')
    if len(changes) == 1:
        change = changes[0]
        if change['previousVsBefore']['alias'] != 'equal' or change['pageVsAfter']['alias'] != 'equal':
            reasons.append('expected-broadcast-aliases-unconfirmed')
        if change['previousVsBefore']['exact'] != 'equal' or change['pageVsAfter']['exact'] != 'equal':
            reasons.append('exact-paths-unconfirmed')
        if change['primaryAssociation'] != 'confirmed':
            reasons.append('primary-association-unconfirmed')

    return {
        'confirmed': not reasons,
        'reasons': reasons,
        'before': before.summary(), 'after': after.summary(),
        'secondaryComparison': secondary,
        'primaryReference': {'status': reference_status, 'secondaryConflictBefore': conflicts[0],
                             'secondaryConflictAfter': conflicts[1]},
        'observation': {'window': window, 'interruption': interruption,
                        'sequence': sequence_status, 'messageCount': count,
                        'changeCount': len(changes) if sequence_status == 'accepted' else None,
                        'unexpectedCount': unexpected if sequence_status == 'accepted' else None,
                        'closeCount': closed if sequence_status == 'accepted' else None},
        'changes': changes,
    }
