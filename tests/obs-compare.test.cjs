'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {connect,cli} = require('./client.cjs');
const {compare} = require('../integrations/obs/obs-compare.cjs');
const obs = 'obs.stream.status', tp = 'tp.obs.stream.status';

test('B10 · Empfangsalter beider Quellen, ungültige Zeiten und Zuordnung',()=>{
  const direct = {source:obs,session:1,receivedMs:0,value:{outputActive:false,outputReconnecting:false}};
  const portal = {source:tp,session:1,receivedMs:0,value:'stopped'};
  for (const [a,b] of [[null,portal],[direct,null],[null,null]]) {
    assert.equal(compare(a,b,1,10).checks.same,null);
  }
  assert.equal(compare(direct,portal,1,NaN).checks.same,null);
  for (const age of [499,500,501]) {
    const fresh = {receivedMs:age};
    for (const [a,b] of [[direct,portal],[direct,{...portal,...fresh}],[{...direct,...fresh},portal]]) {
      assert.equal(compare(a,b,1,age).checks.same,age<=500 ? true : null);
    }
  }
  for (const change of [{source:obs},{session:0},{valid:false},{receivedMs:null},{receivedMs:-1},
    {receivedMs:11},{value:null},{value:'Stopped'},{value:false},{value:'unknown'}]) {
    assert.equal(compare(direct,{...portal,...change},1,10).checks.same,null);
  }
  for (const change of [{source:tp},{session:0},{value:null},{value:{}},
    {value:{outputActive:'false',outputReconnecting:false}}]) {
    assert.equal(compare({...direct,...change},portal,1,10).checks.same,null);
  }
});

test('MCP09 · TP ohne erste Meldung, keine freien Werte und kein Durchreichen in andere Fälle',async t=>{
  const {call,close} = await connect();
  t.after(close);
  const args = {profile:tp};
  const description = (await call('list_profiles')).profiles.find(p=>p.profile===tp);
  assert.equal(description.source,'simulated-touch-portal');
  assert.equal(description.localOnly,true);
  assert.equal(description.access,'read');
  assert.equal((await call('get_states',{...args,streamState:'stopped'})).error,'invalid-input');
  assert.equal((await call('run_test',{testId:'O03',session:1})).error,'invalid-input');
  await call('run_test',{testId:'O04'});
  for (const result of [await call('get_states',args),cli('get_states',args)]) {
    assert.equal(result.via,'touch-portal');
    assert.equal(result.valid,false);
    assert.deepEqual(result.state,{name:tp,reply:true,valid:false,reason:'uninitialized',values:{streamState:null}});
  }
});

test('B10/MCP09 · Paare, Widerspruch, Ausfall, Sitzungswechsel und Wiederverbindung',async t=>{
  const {call,close} = await connect();
  t.after(close);
  const expected = {
    O03:[true,null],O04:[true,null],O05:[false,'stream-state'],O06:[null,'uninitialized'],
    O07:[null,'timeout'],O08:[null,'stale'],O09:[null,'old-session'],O10:[true,null],
    O11:[null,'reconnecting'],O12:[null,'ambiguous'],O13:[null,'wrong-source'],
    O14:[null,'stale'],O15:[null,'unsupported'],O16:[false,'stream-state'],O17:[null,'stale']
  };
  for (const [testId,[same,reason]] of Object.entries(expected)) {
    const {report} = await call('run_test',{testId});
    assert.equal(report.outcome,same===null?'unknown':same?'passed':'mismatch',testId);
    assert.equal(report.checks.same,same,testId);
    assert.equal(report.firstDeviation,reason,testId);
    assert.equal(report.independent,false);
    const {direct,touchPortal,session,discarded} = report.comparison;
    assert.equal(direct.source,obs);
    assert.equal(touchPortal.source,tp);
    if (testId==='O13') {
      assert.equal(touchPortal.receivedSource,obs);
      assert.equal(touchPortal.value,null);
      assert.equal(touchPortal.receivedMs,null);
    }
    assert.equal(direct.valid && touchPortal.valid,same!==null);
    if (['O06','O07'].includes(testId)) {
      assert.equal(touchPortal.value,null);
      assert.equal(touchPortal.receivedMs,null);
      assert.equal(report.comparison.expected,'stopped');
    }
    if (testId==='O09') assert.notEqual(touchPortal.session,session);
    if (testId==='O10') {
      assert.equal(discarded.reason,'old-session');
      assert.equal(discarded.valid,false);
      assert.equal(touchPortal.session,2);
      assert.equal(touchPortal.value,'started');
    }
    if (testId==='O17') assert.equal(touchPortal.valid,false);
  }
});

test('MCP06/09 · Transportfehler lassen die OBS-Messung erhalten und den Vergleich offen',async()=>{
  for (const [fault,reason] of Object.entries({
    old:'stale-ticket',missing:'timeout',invalid:'invalid-state',offline:'bridge-offline'
  })) {
    const server = await connect(fault);
    try {
      const args = {testId:'O03'};
      const {report} = await server.call('run_test',args);
      assert.deepEqual(report.comparison,cli('run_test',args,fault).report.comparison);
      assert.equal(report.checks.same,null);
      assert.equal(report.comparison.direct.value.outputActive,false);
      assert.equal(report.comparison.touchPortal.value,null);
      assert.equal(report.firstDeviation,reason);
      assert.doesNotMatch(JSON.stringify(report),/PRIVATE_MARKER|[0-9a-f]{48}/);
    } finally { await server.close(); }
  }
});

test('B10 · ein ungültiges Kennzeichen bleibt ungültig, nur bereinigte Felder ausgeben',()=>{
  const marker='PRIVATE_MARKER';
  const direct={source:obs,session:1,receivedMs:10,value:{outputActive:true,outputReconnecting:false}};
  const portal={source:tp,session:1,receivedMs:10,value:'started'};
  for (const change of [{valid:false,reason:''},{valid:false,reason:0},{valid:'false'},
      {valid:null},{valid:0},{valid:undefined},{reason:false},{reason:marker},{source:marker},
      {receivedMs:marker},{session:marker},{value:marker}]) {
    for (const inputs of [[{...direct,...change},portal],[direct,{...portal,...change}]]) {
      const result=compare(...inputs,1,10);
      assert.equal(result.outcome,'unknown');
      assert.equal(result.checks.same,null);
      assert.ok(result.firstDeviation);
      assert.doesNotMatch(JSON.stringify(result),/PRIVATE_MARKER/);
    }
  }
  const clean=compare({...direct,extra:marker,value:{...direct.value,private:marker}},
    {...portal,extra:marker,sequence:marker},1,10);
  assert.equal(clean.outcome,'passed');
  assert.doesNotMatch(JSON.stringify(clean),/PRIVATE_MARKER/);
  assert.doesNotMatch(JSON.stringify(compare(direct,portal,marker,marker)),/PRIVATE_MARKER/);
});

test('B10 · alle Paarungen an beiden Zeitgrenzen, Wiederverbindung und Generationen',()=>{
  let total=0,passed=0,conflict=0,unknown=0;
  for (const active of [false,true]) for (const reconnect of [false,true])
  for (const state of ['started','stopped','unknown']) for (const a of [-1,0,499,500,501])
  for (const b of [-1,0,499,500,501]) for (const sessionA of [1,2]) for (const sessionB of [1,2]) {
    const direct={source:obs,session:sessionA,receivedMs:1000-a,
      value:{outputActive:active,outputReconnecting:reconnect}};
    const portal={source:tp,session:sessionB,receivedMs:1000-b,value:state};
    const result=compare(direct,portal,2,1000);
    const usable=sessionA===2 && sessionB===2 && !reconnect && state!=='unknown'
      && a>=0 && a<=500 && b>=0 && b<=500;
    const same=usable?active===(state==='started'):null;
    assert.equal(result.checks.same,same);
    assert.equal(result.outcome,!usable?'unknown':same?'passed':'mismatch');
    total++;
    if (!usable) unknown++; else if (same) passed++; else conflict++;
  }
  assert.deepEqual([total,passed,conflict,unknown],[1200,18,18,1164]);
});
