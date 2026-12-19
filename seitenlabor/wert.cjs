'use strict';
// Ausschließlich synthetische Tasten. Keine Dateien, Geräte oder Wartezeiten.
const cases = {
  W01:{operation:'if-zero'},
  W02:{operation:'if-zero',start:1},
  W03:{operation:'if-zero',start:1,fault:'ignore-condition'},
  W04:{operation:'if-zero',start:null},
  W05:{operation:'if-zero',start:'${value:demo}'},
  W06:{operation:'increment',start:1},
  W07:{operation:'reset',start:1},
  W08:{fault:'no-effect'},
  W09:{fault:'double-effect'},
  W10:{fault:'placeholder'},
  W11:{fault:'missing-display'},
  W12:{fault:'late-display'},
  W13:{fault:'old-number'},
  W14:{fault:'no-pulse'},
  W15:{fault:'stuck-pulse'},
  W16:{fault:'denied'},
  W17:{fault:'manual-change'},
  W18:{fault:'missing-counter'},
  W19:{fault:'failed-restore'},
  W20:{fault:'manual-roundtrip'},
  W21:{fault:'late-counter'}
};
const windowMs = 1000;

function read(source, raw, atMs) {
  const missing = reason=>({source,value:null,atMs,reason});
  if (raw===null) return {source,value:null,atMs:null,reason:'missing'};
  if (!Number.isSafeInteger(atMs) || atMs<0 || atMs>windowMs) return missing('late');
  if (typeof raw==='string' && raw.startsWith('${value:')) return missing('placeholder');
  if (source==='display-model' && typeof raw==='string' && /^(0|[1-9]\d*)$/.test(raw)) raw=Number(raw);
  if (!Number.isSafeInteger(raw) || raw<0) return missing('invalid');
  return {source,value:raw,atMs,reason:null};
}

function deviation({allowed,condition,counter,display,feedback,restore}) {
  if (counter.before.reason) return 'start-'+counter.before.reason;
  if (!allowed) return 'denied';
  if (counter.after.reason) return 'counter-'+counter.after.reason;
  if (!counter.matches) return condition===false ? 'condition' : 'counter';
  if (display.reason) return 'display-'+display.reason;
  if (!display.matchesCounter) return 'display-conflict';
  if (!feedback.pressed) return 'no-pulse';
  if (!feedback.backToReady) return 'stuck-pulse';
  return restore.reason;
}

function simulateValue(id) {
  const {operation='increment',start=0,fault=null} = cases[id];
  const before = read('counter-model',start,0);
  const allowed = fault!=='denied' && before.value!==null;
  const condition = operation==='if-zero' && before.value!==null ? before.value===0 : null;
  const expected = !allowed ? null : condition===false ? before.value :
    operation==='reset' ? 0 : before.value+1;

  // Das Soll und die Ausführung werden getrennt berechnet.
  let value = before.value, revision = 0;
  function write(next) { value=next; revision++; }
  const writes = allowed && (operation!=='if-zero' || value===0 || fault==='ignore-condition');
  if (writes && fault!=='no-effect') {
    write(operation==='reset' ? 0 : value+1);
    if (fault==='double-effect') write(value+1);
  }
  const after = read('counter-model',fault==='missing-counter'?null:value,
    fault==='late-counter'?windowMs+1:150);
  const delta = before.value===null || after.value===null ? null : after.value-before.value;
  const matches = expected===null || after.value===null ? null : expected===after.value;
  const counter = {before,expected,after,delta,matches};

  const label = fault==='placeholder' ? '${value:demo}' : fault==='missing-display' || value===null
    ? null : String(fault==='old-number'?before.value:value);
  const display = read('display-model',label,fault==='late-display'?windowMs+1:250);
  display.matchesCounter = display.value===null || after.value===null ? null : display.value===after.value;
  const feedback = {source:'button-model',pressed:allowed && fault!=='no-pulse',
    backToReady:allowed && fault!=='stuck-pulse'};

  // Nur eine bestätigte eigene Addition zurücknehmen. Eine zwischenzeitliche
  // Änderung zählt auch dann, wenn inzwischen wieder dieselbe Zahl dort steht.
  const observedRevision = revision;
  if (fault==='manual-change') write(2);
  if (fault==='manual-roundtrip') { write(2); write(1); }
  const restore = {attempted:false,reason:null};
  if (writes && operation!=='reset' && condition!==false && matches===true) {
    if (revision!==observedRevision || value!==after.value) restore.reason='user-change';
    else {
      restore.attempted = true;
      if (fault!=='failed-restore') write(before.value);
      if (value!==before.value) restore.reason='restore-failed';
    }
  }
  restore.finalModelValue = value;
  const result = {id,operation,source:'simulation',windowMs,allowed,condition,actionCalls:writes?1:0,
    counter,display,feedback,restore};
  return {...result,firstDeviation:deviation(result),retries:0};
}
module.exports = {valueIds:Object.keys(cases),simulateValue,read};
