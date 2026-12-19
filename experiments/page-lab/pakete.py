"""Nur lokale Vergleichsarchive lesen, niemals importieren oder starten."""
from pathlib import Path
import hashlib, json, zipfile
base=Path(__file__).resolve().parents[2]
def require(test,reason):
    if not test:raise ValueError(reason)
def sha(b):return hashlib.sha256(b).hexdigest()
def inspect(f,expected):
    require(f.stat().st_size<=4_000_000,'Dateigrenze')
    with zipfile.ZipFile(f) as z:
        names=z.namelist()
        require(len(names)==len(expected) and set(names)=={'fxtest/'+s for s in expected},'Dateiliste')
        require(sum(x.file_size for x in z.infolist())<=8_000_000,'Archivgrenze')
        require(z.testzip() is None,'CRC')
        files={n:sha(z.read(n)) for n in names}
        manifest=json.loads(z.read('fxtest/entry.tp'))
        profiles=json.loads(z.read('fxtest/profiles.json'))
        reference=json.loads((base/'references/r002-entry.json').read_bytes())
        key='plugin_start_cmd_windows'
        cmd=manifest.pop(key)
        refcmd=reference.pop(key)
        require(cmd.endswith(r'" "%TP_PLUGIN_FOLDER%fxtest\core.cjs"') and manifest==reference,'Manifest')
        cat,=manifest['categories']
        actions={a['id'] for a in cat['actions']}
        events={e['id'] for e in cat['events']}
        require(len(actions)==len(events)==len(profiles)==5,'Profilanzahl')
        for p in profiles:
            prefix=manifest['id']+'.'+p
            require(prefix+'.reply' in actions and prefix+'.start' in events,'Profilbezug')
        return dict(sha256=sha(f.read_bytes()),plugin=manifest['id'],version=manifest['version'],
                    startMatchesReference=cmd==refcmd,files=files)
if __name__=='__main__':
    expected={'core.cjs','profiles.json','entry.tp'}
    a=inspect(base/'.build/fx-testbruecke-r002-vergleich.tpp',expected)
    b=inspect(base/'.build/fx-testbruecke-r003-offline.tpp',expected|{'catalog.cjs','discord.cjs'})
    report=dict(r002=a,r003=b,changed=sorted(k for k in a['files'].keys()&b['files'].keys() if a['files'][k]!=b['files'][k]),
                added=sorted(b['files'].keys()-a['files'].keys()),sameId=a['plugin']==b['plugin'],installed=False)
    print(json.dumps(report,indent=2))
