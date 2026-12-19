"""HG07 · Zweite Anzeige mit getrennten lokalen Zuständen. Nur Archivbau."""
import json

import anzeige as original
from werkbank import OUTPUT, HERE

TITLE = 'FX Anzeige A r001'
PLUGIN = 'de.fxde84.fxhgsolo'
PHASE = PLUGIN+'.phase'
MEMBER = 'fxhgsolo/entry.tp'
MODULE = OUTPUT/'FX-HG-Solo-r001.tpp'
PAGE = OUTPUT/'FX-Anzeige-A-r001.tpz2'


def manifest():
    spec = original.manifest()
    spec.update(id=PLUGIN, name='FX HG Solo')
    group, = spec['categories']
    group.update(id=PLUGIN+'.lab', name=spec['name'])
    for state in group['states']:
        state['id'] = state['id'].replace(original.PLUGIN, PLUGIN)
        state['desc'] = state['desc'].replace('HG05', 'HG07')
    return spec


def layout():
    obj = original.layout()
    obj.update(KEY_ID='fxlabsolo01', KEY_TITLE=TITLE)
    for i, button in enumerate(obj['BUTTONS'][0][:3]):
        button['id'] = 'fxlab01hg07'+str(i)
        for event in button['E']:
            if event['KEY_TYPE'] == 'ON_STATE_AWARENESS_CHANGE':
                event['KEY_STATE_ID'] = PHASE
            elif event['KEY_TYPE'] == 'PLUGIN_VISUALS_CHANGE':
                event['kSI'] = event['kSI'].replace(original.PLUGIN, PLUGIN)
                event['kSS'] = event['kSS'].replace('HG05', 'HG07')
    return obj


def build():
    return original.build_pair(MODULE, MEMBER, manifest(), PAGE, layout())


if __name__ == '__main__':
    print(json.dumps(build()))
