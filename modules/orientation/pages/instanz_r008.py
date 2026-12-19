"""Zwei native Ziele ohne eigene Navigation. Die Instanz wählt das Windows-Ereignis."""
import json
from pakete import OUTPUT, HERE, standardtaste, package, write, compact, check
import automatik_r007 as prior

FILE = OUTPUT / 'FX-Drehung-Instanz-r008.tpz2'


def versioned(obj):
    return json.loads(compact(obj).replace('r007', 'r008').replace('rot07', 'rot08'))


def layout(side):
    obj = versioned(prior.layout(side))
    # Nur das globale Drehereignis darf wechseln. Keine Bindung an r006.
    row = 8 // obj['KEY_COLUMNS']
    grid = obj['BUTTONS']
    grid[row][0]['E'] = []
    grid[row][1] = standardtaste(grid[row][1]['id'], 'r008', background='193958')
    return obj


def archive():
    data = dict(pages=[compact(layout(s)) for s in ('Quer', 'Hoch')],
                values=versioned(prior.VALUES), flows=[])
    check(all(k not in compact(data) for k in ('r007', 'rot07', 'rot06', 'GOTO_PAGE')))
    return package([('version.json', dict(version=2)), ('data.json', data)])


if __name__ == '__main__':
    print(json.dumps(write(FILE, archive())))
