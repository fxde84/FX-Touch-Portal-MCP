'use strict';
// Kein eingebauter Touch-Portal-Zustand. Nur die simulierte Gegenseite
// der Brücke darf diesen begrenzten Rückmeldevertrag beantworten.
const obs = 'obs.stream.status';
const tp = 'tp.obs.stream.status';
const states = ['started','stopped','unknown'];
const fields = {[tp]:{streamState:states}};
const extra = {[tp]:{name:'OBS-Rückmeldung (Simulation)',
  fields:{streamState:['Streamstatus','demo_obs_stream_feedback',...states]}}};
const fixtures = {[tp]:(streamState='unknown')=>({streamState})};
const normalize = {[tp]:state=>state.values.streamState === 'unknown'
  ? {...state,valid:false,reason:'uninitialized',values:{streamState:null}} : state};
const windowMs = 500;

// Beide Zeitstempel beziehen sich auf dieselbe virtuelle monotone Uhr.
// Eine neue Abfrage eines alten Ereignisses ändert dessen Empfangszeit nicht.
const knownReasons = new Set(['missing','invalid-state','wrong-source','old-session','invalid-time',
  'stale','reconnecting','uninitialized','timeout','unsupported','stale-ticket','bridge-offline','ambiguous']);
const positive = n=>Number.isSafeInteger(n) && n>0;
const timestamp = n=>Number.isSafeInteger(n) && n>=0;
function assess(sample,expected,session,now) {
  if (!sample) return {source:expected,session:null,receivedMs:null,value:null,
    valid:false,reason:'missing'};
  const {source,receivedMs,value} = sample;
  const sequence = positive(sample.sequence) ? sample.sequence : undefined;
  const generation = positive(sample.session) ? sample.session : null;
  if (source !== expected) return {source:expected,receivedSource:[obs,tp].includes(source)?source:null,
    sequence,session:generation,receivedMs:null,value:null,valid:false,reason:'wrong-source'};
  const safeValue = source === obs
    ? typeof value?.outputActive === 'boolean' && typeof value.outputReconnecting === 'boolean'
      ? {outputActive:value.outputActive,outputReconnecting:value.outputReconnecting} : null
    : value === 'stopped' || value === 'started' ? value : null;

  // Nur bekannte Gründe übernehmen. Auch ein leerer Grund darf valid=false nie aufheben.
  let reason = null;
  if (!positive(session) || generation !== session) reason = 'old-session';
  else if (sample.reason != null) reason = knownReasons.has(sample.reason)?sample.reason:'invalid-state';
  else if (Object.hasOwn(sample,'valid') && sample.valid !== true) reason = 'invalid-state';
  else if (!timestamp(now) || !timestamp(receivedMs) || receivedMs>now) reason = 'invalid-time';
  else if (now-receivedMs > windowMs) reason = 'stale';
  else if (safeValue===null) reason = source === obs ? 'invalid-state':'uninitialized';
  else if (source === obs && safeValue.outputReconnecting) reason = 'reconnecting';
  return {source,sequence,session:generation,receivedMs:timestamp(receivedMs)?receivedMs:null,
    value:safeValue,reason,valid:reason===null};
}

function compare(first,second,session,now) {
  const direct = assess(first,obs,session,now);
  const touchPortal = assess(second,tp,session,now);
  const expected = direct.valid ? (direct.value.outputActive ? 'started':'stopped') : null;
  const same = direct.valid && touchPortal.valid ? expected === touchPortal.value : null;
  const firstDeviation = direct.reason ?? touchPortal.reason ?? (same ? null : 'stream-state');
  return {outcome:same === null ? 'unknown' : same ? 'passed':'mismatch',
    firstDeviation,checks:{same},independent:false,
    comparison:{session:positive(session)?session:null,nowMs:timestamp(now)?now:null,
      windowMs,expected,direct,touchPortal}};
}

// Vollständig festgelegte Eingaben. Keine Adressen, Felder oder Zeitreihen vom Client.
const inactive = {active:false}, active = {active:true};
const stopped = {state:'stopped'}, started = {state:'started'};
const plans = {
  O03:[inactive,stopped],
  O04:[active,started],
  O05:[active,stopped],
  O06:[inactive,{}],
  O07:[inactive,{missing:true},{now:450}], // Abfrage ab 100 ms, Brückenfrist 350 ms
  O08:[inactive,{...stopped,at:0},{now:501}],
  O09:[active,started,{restart:true}],
  O10:[active,stopped,{restart:true,refresh:started}],
  O11:[{...active,reconnecting:true},started],
  O12:[inactive,{...stopped,ambiguous:true}],
  O13:[inactive,{duplicate:true}],
  O14:[{...inactive,at:0},stopped,{now:501}],
  O15:[{unavailable:true},stopped],
  O16:[inactive,started],
  O17:[active,started,{now:701}]
};
async function replay(read,[direct,portal,{restart=false,refresh,now=200}={}]) {
  let session = 1, sequence = 0;
  async function measure(source,input,at) {
    const sample = {source,sequence:++sequence,session,receivedMs:null,value:null};
    if (input.missing) return {...sample,reason:'timeout'};
    let state;
    try {
      state = await read(source,source === obs ? input : input.state);
    } catch (error) {
      if (error.message === 'cancelled' || error.name === 'AbortError') throw error;
      const reason = ['timeout','unsupported','stale-ticket','invalid-state','bridge-offline'].includes(error.message)
        ? error.message : 'bridge-offline';
      return {...sample,reason};
    }
    if (state.name !== source || state.reply !== true) return {...sample,reason:'wrong-source'};
    if (state.valid === false) return {...sample,reason:state.reason};
    return {...sample,receivedMs:input.at ?? at,
      value:source === obs ? state.values : state.values.streamState,
      reason:input.ambiguous ? 'ambiguous' : null};
  }
  const previous = restart ? await measure(tp,portal,50) : null;
  if (restart) session++;
  const first = await measure(obs,direct,100);
  const second = portal.duplicate ? await measure(obs,direct,200) :
    previous && !refresh ? previous : await measure(tp,refresh ?? portal,200);
  const result = compare(first,second,session,now);
  if (previous && refresh) result.comparison.discarded = assess(previous,tp,session,now);
  return result;
}
const cases = Object.fromEntries(Object.entries(plans).map(([id,plan])=>
  [id,{profiles:[obs,tp],run:read=>replay(read,plan)}]));
module.exports = {fields,extra,fixtures,normalize,cases,compare};
