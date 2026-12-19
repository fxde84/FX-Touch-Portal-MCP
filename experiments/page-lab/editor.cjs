'use strict';
// Eigenständiges Modell, ohne Zugriff auf Seiten, Geräte, Dateien oder Brücke.
const {z} = require('zod');
const {valueIds,simulateValue} = require('./wert.cjs');
const {holdIds,simulateHold} = require('./halten.cjs');
const windowMs = 1000;
const routes = {
  selection:{page:'B',dialog:null},
  showDesktop:{page:'B',dialog:'closed'},
  runSecondLine:{page:'A',dialog:'open'},
  press:{page:null,dialog:null},
  event:{page:null,dialog:null}
};
const paths = ['selection','showDesktop','runSecondLine','press'];
const controls = {
  N05:'page-only',N06:'double-effect',N07:'no-tablet',N08:'no-broadcast',
  N09:'late',N10:'two-devices',N11:'manual',N12:'reconnect',N13:'cancel',
  N14:'wrong-target',N15:'foreign-device',N16:'duplicate-broadcast',
  N17:'duplicate-trigger',N18:'ack-only',N19:'event',N20:'denied',
  N21:'offline',N22:'late-tablet',N23:'stale-reply',N24:'wrong-start',N25:'wrong-order'
};
const ids = [...paths.map((_,i)=>'N0'+(i+1)),...Object.keys(controls)];

// Die zwei Zeilen sind die gesamte zulässige Modellaktion. Eine Testnummer
// bekommt höchstens eine Ausführung, auch beim Aufruf als Testereignis.
function flow() {
  let invoked = false, counter = 0, page = 'A';
  const trace = [];
  function invoke(allowed) {
    if (!allowed || invoked) return false;
    invoked = true;
    counter++;
    trace.push('increment');
    page = 'B';
    trace.push('go-B');
    return true;
  }
  return {invoke,trace,get counter(){return counter;},get page(){return page;}};
}

// pageChange trägt keine Testnummer. Nur innerhalb eines einzelnen
// Versuchs zuordnen. Gerätebezug nur als lokales Vergleichsergebnis behalten.
function correlate({changes,tablet,devices,manual,session,cancelled}) {
  const fresh = time=>Number.isSafeInteger(time) && time>=0 && time<=windowMs;
  const event = changes[0];
  const source = 'pageChange+tablet-model';
  const unclear = reason=>({source,target:null,reason});
  if (cancelled) return unclear('cancelled');
  if (session!==1) return unclear('session-changed');
  if (devices!==1) return unclear('ambiguous-device');
  if (manual) return unclear('manual-change');
  if (!changes.length) return unclear('missing-broadcast');
  if (changes.length!==1) return unclear('ambiguous-broadcast');
  if (event.sameDevice!==true) return unclear('foreign-device');
  if (event.previous!=='A') return unclear('wrong-start');
  if (!fresh(event.atMs)) return unclear('late-broadcast');
  if (!tablet) return unclear('missing-tablet');
  if (!fresh(tablet.atMs)) return unclear('late-tablet');
  if (event.page!==tablet.page) return unclear('conflict');
  if (event.page!=='B') return unclear('wrong-target');
  return {source,target:tablet.page,reason:null};
}

function simulate(id) {
  const testNumber = ids.indexOf(id)+1, fault = controls[id];
  const trigger = paths[testNumber-1] ?? (['event','ack-only','denied','offline','stale-reply'].includes(fault)
    ? 'event':'press');
  const start = {editor:'A',device:'A',counter:0,session:1};
  const isEditor = trigger!=='press' && trigger!=='event';
  const editor = {source:isEditor?'editor-model':'unmeasured',...routes[trigger]};
  const paired = fault!=='offline', allowed = paired && fault!=='denied' && fault!=='cancel';
  const reply = trigger!=='event' ? null : !allowed ? null : fault!=='stale-reply';
  const model = flow();
  if (!isEditor && !['page-only','ack-only','stale-reply'].includes(fault)) model.invoke(allowed);
  const duplicateBlocked = fault==='duplicate-trigger' && !model.invoke(true);
  // Gestörte Messungen liegen außerhalb der Auslösesperre.
  const trace = fault==='wrong-order' ? [...model.trace].reverse() : model.trace;
  const after = isEditor ? null : model.counter + (fault==='double-effect' ? 1:0);
  const counter = {source:isEditor?'unmeasured':'counter-model',before:start.counter,after,
    delta:after===null ? null : after-start.counter};
  const page = isEditor || fault==='page-only' ? 'B' : model.page;
  const event = {previous:fault==='wrong-start'?'B':'A',page,
    atMs:fault==='late'?windowMs+1:150,sameDevice:fault!=='foreign-device'};
  const changes = page==='A' || fault==='no-broadcast' ? [] :
    fault==='duplicate-broadcast' ? [event,{...event,atMs:175}] : [event];
  const tablet = fault==='no-tablet' ? null :
    {source:'tablet-model',page:fault==='wrong-target'?'A':page,atMs:fault==='late-tablet'?windowMs+1:250};
  const device = correlate({changes,tablet,devices:fault==='two-devices'?2:1,manual:fault==='manual',
    session:fault==='reconnect'?2:1,cancelled:fault==='cancel'});
  const firstDeviation = !paired ? 'offline' : fault==='denied' ? 'denied' : fault==='cancel' ? 'cancelled' :
    reply===false ? 'stale-reply' : duplicateBlocked ? 'duplicate-trigger' :
    counter.delta===null ? 'unmeasured-counter' : counter.delta!==1 ? 'counter' :
    trace.join(',')!=='increment,go-B' ? 'order' : device.reason;
  const flowConfirmed = firstDeviation===null;
  return {id,testNumber,trigger,control:fault ?? null,source:'simulation',start,windowMs,
    bridge:{paired,reply},counter,editor,pageChange:changes,tablet,device,trace,
    duplicateBlocked,retries:0,firstDeviation,flowConfirmed,
    fullPressConfirmed:trigger==='press' && flowConfirmed,realTouch:'untested'};
}

const definitions = {
  compare_navigation:['Vier getrennte Wege ab A mit Zähler 0.',z.strictObject({})],
  simulate_navigation:['Einen festen Navigationsfall im Modell prüfen.',z.strictObject({caseId:z.enum(ids)})],
  simulate_value_button:['Bedingung, Zähler, Anzeige und Druckfeedback im Modell prüfen.',
    z.strictObject({caseId:z.enum(valueIds)})],
  simulate_hold:['Eine feste Folge von Halte- und Loslassmeldungen im Modell prüfen.',
    z.strictObject({caseId:z.enum(holdIds)})]
};
const tools = Object.entries(definitions).map(([name,[description,schema]])=>({
  name,description,inputSchema:z.toJSONSchema(schema),annotations:{readOnlyHint:true,openWorldHint:false}
}));
function call(name,args) {
  const base = {source:'simulation',live:false};
  if (!Object.hasOwn(definitions,name)) return {...base,error:'permission-denied'};
  if (!definitions[name][1].safeParse(args).success) return {...base,error:'invalid-input'};
  if (name==='simulate_value_button') return {...base,attempt:simulateValue(args.caseId)};
  if (name==='simulate_hold') return {...base,attempt:simulateHold(args.caseId)};
  return name==='compare_navigation' ? {...base,attempts:ids.slice(0,4).map(simulate)}
    : {...base,attempt:simulate(args.caseId)};
}
if (require.main===module) {
  try {
    const [mode,name,json='{}',...other] = process.argv.slice(2);
    if (mode!=='--simulation' || !name || other.length) throw Error();
    const result = call(name,JSON.parse(json));
    console.log(JSON.stringify(result));
    if (result.error) process.exitCode = 1;
  } catch { process.exitCode = 2; }
}
module.exports = {call,tools,correlate,flow};
