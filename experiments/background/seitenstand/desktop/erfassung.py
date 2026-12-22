"""Offline-Erfassung: zwei getrennte Kopplungen mit flüchtigem Feldvergleich.

Der Aufrufer stellt ausschließlich künstliche Verbindungen als Context Manager
bereit. Es gibt keinen voreingestellten Verbindungsweg, keine CLI und keine
Ausgabe der empfangenen Nachrichten.
"""

from contextlib import contextmanager
import json
import time

from leseprobe import Channel, Stop, check_info
import feldvergleich


_NS_PER_MS = 1_000_000
# Eine Sekunde Reserve für reale Wait-/Scheduling- und Auswertungszeit.
# Die harte Grenze in feldvergleich gilt weiterhin für die gemessene Dauer.
DEFAULT_OBSERVATION_MS = 29_000
_STOP_CODES = frozenset({
    'no-info', 'pair-refused', 'partial-frame', 'disconnected', 'oversize',
    'message-limit', 'duplicate-key', 'invalid-packet', 'repeated-info',
    'remote-closePlugin', 'clock-invalid',
})


def _milliseconds(start, end):
    delta = end - start
    # Auch ein Bruchteil einer Millisekunde über dem Limit bleibt erkennbar.
    return -(-delta // _NS_PER_MS) if delta >= 0 else delta // _NS_PER_MS


def _error(exc, channel):
    if isinstance(exc, Stop) and len(exc.args) == 1 and type(exc.args[0]) is str:
        code = exc.args[0]
        if code == 'disconnected' and channel.pending:
            return 'partial-frame'
        if code in _STOP_CODES:
            return code
    if isinstance(exc, (UnicodeError, json.JSONDecodeError)):
        return 'invalid-packet'
    if isinstance(exc, TimeoutError):
        return 'transport-timeout'
    return 'unavailable'


def _pair_report():
    return {'connection': 'not-attempted', 'connectionError': None,
            'pairError': None, 'pairMs': None, 'frameCount': None}


@contextmanager
def _connection(connect, record):
    record['connection'] = 'opening'
    try:
        with connect() as sock:
            record['connection'] = 'open'
            try:
                yield sock
            finally:
                record['connection'] = 'closing'
                sock.close()
    except Exception:
        record['connectionError'] = ('open-failed' if record['connection'] == 'opening'
                                     else 'close-failed')
        record['connection'] = 'failed'
        raise
    else:
        record['connection'] = 'closed'


def _read_info(channel, record, started, clock_ns):
    try:
        message = channel.request_info()
        check_info(message)
        return message
    except Exception as exc:
        record['pairError'] = _error(exc, channel)
        return None
    finally:
        record['pairMs'] = _milliseconds(started, clock_ns())
        record['frameCount'] = channel.count


def _observe(channel, window, observation_ms, on_ready, clock_ns):
    messages = []
    # Bytes, die beim Pair-Read schon hinter der info ankamen, können nicht
    # der anschließenden Bereitschaft zugeordnet werden. Trotzdem auswerten.
    buffered_before_ready = bool(channel.pending)
    started = clock_ns()
    deadline = started + observation_ms * _NS_PER_MS
    try:
        if on_ready is not None:
            on_ready()
        while True:
            now = clock_ns()
            if now < started:
                raise Stop('clock-invalid')
            if now >= deadline:
                # Nur bereits empfangene Daten vollständig prüfen. Ein neuer
                # Socket-Read nach dem Fenster gehört nicht mehr zur Probe.
                if not channel.pending:
                    break
                if b'\n' not in channel.pending:
                    raise Stop('partial-frame')
            message = channel.receive(max(0, deadline - now) / 1_000_000_000)
            if message is None:
                # Ein Timeout kann durch die Zeitauflösung etwas vor der
                # äußeren Frist liegen. Das Fenster läuft bis zur Messgrenze.
                continue
            messages.append(message)
            if message.get('type') == 'closePlugin':
                raise Stop('remote-closePlugin')
            if message.get('type') == 'info':
                raise Stop('repeated-info')
    except Exception as exc:
        window['error'] = _error(exc, channel)
    finally:
        window['elapsedMs'] = _milliseconds(started, clock_ns())
        if window['error'] is None:
            if window['elapsedMs'] > feldvergleich.MAX_OBSERVATION_MS:
                window['error'] = 'window-over-limit'
            elif window['elapsedMs'] < observation_ms:
                window['error'] = 'early-timeout'
            elif buffered_before_ready:
                window['error'] = 'pre-window-data'
        window['completed'] = window['error'] is None
    return messages


def capture(connect, *, observation_ms=DEFAULT_OBSERVATION_MS,
            on_ready=None, primary_reference=None, clock_ns=time.monotonic_ns):
    """Begrenzt passiv erfassen und im selben Aufruf datensparsam auswerten.

    Die Beobachtungszeit beginnt mit der Bereitschaftsmeldung. Standardmäßig
    sind 29 Sekunden vorgesehen, mit einer Sekunde Reserve bis zur Grenze.
    Die beiden
    Kopplungszeiten werden getrennt gemessen. Nach einer gültigen Vorab-info
    ist auch bei einer unterbrochenen Beobachtung eine Folge-info möglich,
    sobald die erste Verbindung erfolgreich geschlossen wurde.
    """
    before_record, after_record = _pair_report(), _pair_report()
    window = {'elapsedMs': None, 'completed': False, 'error': None}
    before_info = after_info = messages = first_socket = None

    if type(observation_ms) is not int or not 0 <= observation_ms <= feldvergleich.MAX_OBSERVATION_MS:
        window['error'] = 'invalid-window'
    else:
        started = clock_ns()
        try:
            with _connection(connect, before_record) as first_socket:
                channel = Channel(first_socket)
                before_info = _read_info(channel, before_record, started, clock_ns)
                if before_info is not None:
                    messages = _observe(channel, window, observation_ms, on_ready, clock_ns)
                    before_record['frameCount'] = channel.count
        except Exception:
            # Fehler beim Öffnen/Schließen werden durch _connection begrenzt.
            pass
        if before_record['pairMs'] is None:
            before_record['pairMs'] = _milliseconds(started, clock_ns())

        if before_info is not None and before_record['connection'] == 'closed':
            started = clock_ns()
            try:
                with _connection(connect, after_record) as sock:
                    if sock is first_socket:
                        after_record['pairError'] = 'connection-reused'
                    else:
                        after_info = _read_info(Channel(sock), after_record, started, clock_ns)
            except Exception:
                pass
            if after_record['pairMs'] is None:
                after_record['pairMs'] = _milliseconds(started, clock_ns())

    interrupted = (not window['completed'] or before_record['connection'] != 'closed' or
                   after_record['connection'] != 'closed' or after_record['pairError'] is not None)
    comparison = feldvergleich.evaluate(before_info, messages, after_info,
                                        elapsed_ms=window['elapsedMs'], interrupted=interrupted,
                                        primary_reference=primary_reference)
    return {'comparison': comparison,
            'transport': {'before': before_record, 'window': window, 'after': after_record}}
