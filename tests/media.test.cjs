'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {connect,cli} = require('./client.cjs');
const {replay} = require('../integrations/media/media.cjs');

function comparable({reportId,createdAt,durationMs,...data}) {
  assert.ok(reportId && Date.parse(createdAt) && durationMs>=0);
  return data;
}
test('MCP08 · Mediaplayer als Leseprofil und M01–M06 über beide Zugänge',async t=>{
  const {call,close} = await connect();
  t.after(close);
  const args = {profile:'media.demo.status'};
  const {state} = await call('get_states',args);
  assert.deepEqual(state,cli('get_states',args).state);
  assert.equal(state.values.playback,'stopped');
  const reports = {};
  for (const testId of ['M01','M02','M03','M04','M05','M06']) {
    const actual = await call('run_test',{testId});
    const local = cli('run_test',{testId});
    assert.equal(actual.error,local.error);
    assert.deepEqual(comparable(actual.report),comparable(local.report));
    const {reportId} = actual.report;
    assert.deepEqual((await call('get_test_report',{reportId})).report,actual.report);
    reports[testId] = actual.report;
  }
  const {M01,M02,M03,M04,M05,M06} = reports;
  assert.equal(M01.outcome,'passed');
  assert.equal(M01.delayMs,250);
  assert.deepEqual(M01.observations.map(o=>o.atMs),[0,0,100,350]);
  assert.equal(M02.outcome,'mismatch');
  assert.equal(M02.deadlineMs,600);
  assert.equal(M02.firstDeviation,'confirmation-window');
  assert.equal(M02.direct,'playing');
  assert.equal(M02.touchPortal,'stopped');
  assert.equal(M02.observations.at(-1).atMs,700);
  assert.equal(M03.outcome,'unknown');
  assert.equal(M03.stale,true);
  assert.equal(M03.lastDirect,'playing');
  assert.equal(M03.direct,'unknown');
  assert.equal(M04.outcome,'passed');
  assert.equal(M04.discarded,1);
  assert.equal(M04.direct,'paused');
  assert.equal(M05.outcome,'passed');
  assert.equal(M05.checks.same,true);
  assert.equal(M05.checks.event,'unconfirmed');
  assert.equal(M05.delayMs,null);
  assert.equal(M06.outcome,'mismatch');
  assert.equal(M06.acknowledgements,1);
  assert.equal(M06.checks.effect,false);
  assert.equal(M06.firstDeviation,'effect');
});

test('B07 · Grenze von 500 ms einschließlich, spätere Übereinstimmung bleibt verspätet', async ()=>{
  const read = async (_,playback)=>({values:{playback}});
  for (const delay of [499,500,501]) {
    const result = await replay(read,[[100,'event','playing'],[100+delay,'tp','playing']]);
    assert.equal(result.checks.same,true);
    assert.equal(result.checks.inWindow,delay<=500);
  }
});

const snapshot = async (_,playback)=>({values:{playback}});
test('B08 · feste Schrittgrenze auch bei verworfenen Meldungen, Zeit und Daten prüfen',async ()=>{
  let calls=0;
  const read=(...args)=>{ calls++; return snapshot(...args); };
  for (const kind of ['late','ack','event']) {
    await assert.rejects(replay(read,Array.from({length:10000},()=>[1,kind,'playing'])),/overflow/);
  }
  for (const t of [-1,0.5,'100',NaN,Infinity,1001]) {
    await assert.rejects(replay(read,[[t,'tp','playing']]),/timeline/);
  }
  await assert.rejects(replay(read,[[10,'ack'],[9,'tp','stopped']]),/timeline/);
  assert.equal(calls,0);
  const old=await replay(read,Array.from({length:16},()=>[1000,'late','playing']));
  assert.equal(old.discarded,16);
  assert.equal(old.observations.length,2);
  assert.equal(old.checks.event,'unconfirmed');
  const full=Array.from({length:14},(_,i)=>[i,'event','playing']);
  assert.equal((await replay(read,full)).observations.length,16);
  await assert.rejects(replay(read,[...full,[100,'tp','playing']]),/overflow/);
  for (const result of [null,{values:{}},{values:{playback:'PRIVATE_MARKER'}},
    {valid:false,values:{playback:'playing'}}]) {
    await assert.rejects(replay(async()=>result,[]),{message:'playback'});
  }
});

test('B08 · ohne Neustart kein Wiederanlauf, frühere Momentaufnahme genügt nicht',async ()=>{
  const before=[[10,'event','playing'],[20,'tp','playing'],[100,'disconnect']];
  for (const kind of ['poll','event','late']) {
    const a=await replay(snapshot,[...before,[200,kind,'playing'],[205,'tp','playing']]);
    assert.equal(a.outcome,'unknown');
    assert.equal(a.direct,'unknown');
    assert.equal(a.discarded,1);
    assert.equal(a.checks.same,null);
    assert.equal(a.delayMs,null);
  }
  const restart=[...before,[110,'tp','playing'],[200,'restart','playing']];
  const b=await replay(snapshot,restart);
  assert.equal(b.firstDeviation,'missing-snapshot');
  assert.equal(b.checks.same,null);
  assert.equal(b.touchPortal,'unknown');
  const c=await replay(snapshot,[...restart,[205,'late','paused'],[210,'tp','playing']]);
  assert.equal(c.outcome,'passed');
  assert.equal(c.discarded,1);
  assert.equal(c.delayMs,10);
  const gap=await replay(snapshot,[...before.slice(0,2),[30,'poll','paused'],[40,'tp','paused']]);
  assert.equal(gap.checks.same,true);
  assert.equal(gap.checks.event,'unconfirmed');
  assert.equal(gap.delayMs,null);
});

test('B08 · Abbruch vor dem Start und während der Abfrage beendet die Folge',async ()=>{
  for (const interrupted of [true,false]) {
    const controller=new AbortController();
    if (interrupted) controller.abort();
    let calls=0;
    async function read(...args) { calls++; controller.abort(); return snapshot(...args); }
    await assert.rejects(replay(read,[[1,'event','playing'],[2,'tp','playing']],controller.signal),
      {name:'AbortError'});
    assert.equal(calls,interrupted?0:1);
  }
  const empty=await replay(snapshot,[]);
  assert.equal(empty.observations.length,2);
  assert.equal(empty.checks.event,'unconfirmed');
  assert.equal(empty.direct,'stopped');
});
