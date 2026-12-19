"""HG07/HG08 · Zwei feste Seitenpaare, je Befehl nur ein einziger Zustand."""
import json
import socket
import sys

import anzeige
import laboranzeige
import solo
from probe import Channel, Stop, check, check_info, installed, local

EXPECTED = dict(primary='solo', secondary='display')
SHARED = dict(primary='solo', secondary='solo')
TARGETS = {'phone': solo, 'tablet': anzeige}
SOURCES = {'solo': solo, 'display': anzeige}
STEPS = {key: anzeige.STEPS[key] for key in ('color', 'icon', 'reset')}


def parse(args, *, shared=False):
    if args == ['inspect']:
        return None, 'inspect'
    check(len(args) == 2 and args[0] in (SOURCES if shared else TARGETS)
          and args[1] in STEPS, 'arguments')
    return tuple(args)


def profile(args):
    shared = args[:1] == ['--same-page']
    return shared, args[1:] if shared else args


def guard(root):
    tablet = laboranzeige.guard(root)
    laboranzeige.check_display(root, 'fxhgsolo', solo.manifest(), solo.layout())
    return tablet


def pages(info, tablet):
    pair = laboranzeige.pages(info, tablet)
    for role, value in (
        ('primary', info.get('currentPagePathMainDevice')),
        ('secondary', info['currentPagePathSecondaryDevices'][0].get('currentPagePath')),
    ):
        if value in [p+solo.TITLE+'.tml' for p in ('', '/', '\\')]:
            pair[role] = 'solo'
    return pair


def observe(tablet):
    with local() as conn:
        channel = Channel(conn)
        info = channel.request_info()
        check_info(info)
        check(channel.receive(.25) is None, 'unstable')
        return pages(info, tablet)


def send_once(channel, target, step, tablet, validate, result, *, shared=False):
    expected, modules = (SHARED, SOURCES) if shared else (EXPECTED, TARGETS)
    check(result.get('before') == expected and target in modules and step in STEPS, 'start')
    module = modules[target]
    channel.send(dict(type='pair', id=module.PLUGIN))
    info = channel.receive(4)
    check(info and info.get('type') == 'info' and info.get('status', 'paired') == 'paired'
          and info.get('pluginId', module.PLUGIN) == module.PLUGIN
          and str(info.get('pluginVersion')) == '1', 'pair')
    check(pages(info, tablet) == expected, 'changed')
    check(validate() == tablet and channel.receive(.4) is None, 'context')
    result['attempted'] = True
    channel.send(dict(type='stateUpdate', id=module.PHASE, value=STEPS[step]))
    result['sent'] = True
    check(channel.receive(1) is None, 'message')


def run(args, result):
    shared, args = profile(args)
    target, step = parse(args, shared=shared)
    expected = SHARED if shared else EXPECTED
    root = installed()
    tablet = guard(root)
    result['before'] = observe(tablet)
    if step == 'inspect':
        return
    check(result['before'] == expected, 'start')
    with socket.create_connection(('127.0.0.1', 12136), timeout=3) as sock:
        send_once(Channel(sock), target, step, tablet, lambda: guard(root), result,
                  shared=shared)
    result['after'] = observe(tablet)
    check(result['after'] == expected and guard(root) == tablet, 'end')


if __name__ == '__main__':
    result = dict(attempted=False, sent=False)
    try:
        run(sys.argv[1:], result)
    except Stop as exc:
        result['error'] = str(exc)
    except Exception:
        result['error'] = 'unavailable'
    print(json.dumps(result))
    sys.exit(int('error' in result))
