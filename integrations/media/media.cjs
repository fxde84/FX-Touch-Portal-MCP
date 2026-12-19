'use strict';
const {EventEmitter} = require('node:events');
const profile = 'media.demo.status';
const states = ['stopped','paused','playing'];
const fields = {[profile]:{playback:states}};
const extra = {[profile]:{name:'Demo Player',fields:{playback:['Wiedergabe','demo_playback',...states]}}};
const fixtures = {[profile]:(playback='stopped')=>({playback})};

// Virtuelle Uhr in ms. Die beiden Quellen erhalten getrennte Vorgaben.
// Nur die Touch-Portal-Seite nimmt den Umweg über Ereignis, Ticket und Aktion.
const start = [100,'event','playing'];
const delayed = [350,'tp','playing'];
const plans = {
  M01:[start,delayed],
  M02:[start,[600,'tp','stopped'],[700,'tp','stopped']],
  M03:[start,[180,'disconnect'],delayed],
  M04:[start,[150,'disconnect'],[200,'restart','paused'],[230,'tp','paused'],[300,'late','playing']],
  M05:[delayed,[450,'poll','playing']],
  M06:[[100,'ack'],[350,'poll','stopped'],[600,'tp','stopped']]
};
const windowMs = 500, maxSteps = 16, maxObservations = 16;

async function replay(read,plan,signal) {
  // Auch verworfene Meldungen und Quittungen kosten Arbeit.
  if (!Array.isArray(plan) || plan.length>maxSteps) throw Error('overflow');
  let previous=0;
  for (const [at] of plan) {
    if (!Number.isSafeInteger(at) || at<previous || at>1000) throw Error('timeline');
    previous=at;
  }
  const events = new EventEmitter();
  let time = 0, epoch = 1, discarded = 0, acknowledgements = 0;
  let direct, portal, changedAt, matchedAt;
  let delivered = false;
  const observations = [];
  function record(source,kind,playback,valid=true) {
    const item = {sequence:observations.length+1,source,kind,atMs:time,playback,valid};
    observations.push(item);
    return item;
  }
  function receive(generation,kind,value) {
    if (generation !== epoch || (direct?.valid===false && kind!=='restart')) { discarded++; return; }
    if (!states.includes(value)) throw Error('playback');
    if (kind==='poll' && value!==direct.playback) {
      changedAt=matchedAt=undefined;
      delivered=false;
    }
    direct = record('direct',kind,value);
    if (kind === 'event' || kind === 'restart') {
      changedAt = time;
      matchedAt = undefined;
      delivered = kind === 'event';
    }
  }
  async function sample(value) {
    const state = await read(profile,value);
    signal?.throwIfAborted();
    if (state?.valid===false || !states.includes(state?.values?.playback)) throw Error('playback');
    portal = record('touch-portal','snapshot',state.values.playback);
    if (direct.valid && direct.playback === portal.playback && changedAt !== undefined) matchedAt ??= time;
  }
  events.on('state',receive);
  try {
    signal?.throwIfAborted();
    receive(epoch,'initial','stopped');
    await sample('stopped');
    for (const [at,kind,value] of plan) {
      signal?.throwIfAborted();
      if (observations.length>=maxObservations) throw Error('overflow');
      time = at;
      switch (kind) {
        case 'event': events.emit('state',epoch,kind,value); break;
        case 'tp': await sample(value); break;
        case 'disconnect':
          epoch++;
          changedAt=matchedAt=undefined;
          direct = record('direct',kind,direct.playback,false);
          break;
        case 'restart':
          if (direct.valid) epoch++;
          portal=undefined;
          receive(epoch,kind,value);
          break;
        case 'late': events.emit('state',epoch-1,'event',value); break;
        case 'poll': receive(epoch,kind,value); break;
        case 'ack': acknowledgements++; break; // Vorliegende synthetische Quittung, kein Befehl.
        default: throw Error('step');
      }
    }
  } finally { events.off('state',receive); }
  const delayMs = matchedAt === undefined ? null : matchedAt-changedAt;
  const same = direct.valid && portal ? direct.playback === portal.playback : null;
  const inWindow = same===null || changedAt === undefined ? null :
    delayMs !== null && delayMs <= windowMs;
  const effect = acknowledgements && direct.valid ? direct.playback === 'playing' : null;
  const firstDeviation = !direct.valid ? 'direct-disconnected' : !portal ? 'missing-snapshot' : effect === false ? 'effect' :
    inWindow === false ? 'confirmation-window' : !same ? 'end-state' : null;
  return {
    outcome:same===null ? 'unknown' : firstDeviation ? 'mismatch' : 'passed',
    firstDeviation,windowMs,delayMs,deadlineMs:changedAt === undefined ? null : changedAt+windowMs,
    checks:{same,inWindow,event:delivered ? 'observed' : 'unconfirmed',effect},
    direct:direct.valid ? direct.playback : 'unknown',lastDirect:direct.playback,stale:!direct.valid,
    touchPortal:portal?.playback??'unknown',discarded,acknowledgements,independent:false,observations
  };
}

const cases = Object.fromEntries(Object.entries(plans).map(([id,plan])=>[
  id,{profiles:[profile],run:(read,signal)=>replay(read,plan,signal)}
]));
module.exports = {version:'1',fields,extra,fixtures,cases,replay};
