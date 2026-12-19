'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {randomUUID} = require('node:crypto');
const {spawnSync,spawn} = require('node:child_process');
const {once} = require('node:events');
const {createInterface} = require('node:readline');
const {setTimeout:wait} = require('node:timers/promises');
const {createService} = require('../simulation/service.cjs');
const {reports,limits} = require('../simulation/reports.cjs');
const {connect,cli} = require('./client.cjs');

const names = ['get_status','run_connection_test','list_profiles','get_states','run_test','get_test_report','get_capabilities'];
test('MCP04 · CLI liest eigenen Bericht in einer Sitzung', {timeout:5000}, async t=>{
  const proc = spawn(process.execPath,['cli.cjs','--simulation','--session'],{windowsHide:true});
  t.after(()=>proc.stdin.end());
  const lines = createInterface({input:proc.stdout})[Symbol.asyncIterator]();
  async function call(name,args) {
    proc.stdin.write(JSON.stringify({name,arguments:args})+'\n');
    return JSON.parse((await lines.next()).value);
  }
  const {report} = await call('run_test',{testId:'D01'});
  assert.deepEqual((await call('get_test_report',{reportId:report.reportId})).report,report);
  proc.stdin.end();
  assert.equal((await once(proc,'close'))[0],0);
});
for (const modern of [false,true]) {
  test('MCP01/02 · Werkzeugliste, Kopplung und Rundlauf · '+(modern?'discover':'initialize'),async t=>{
    const {client,call,close} = await connect('ok',modern);
    t.after(close);
    assert.equal(client.getProtocolEra(),modern?'modern':'legacy');
    const {tools} = await client.listTools();
    assert.deepEqual(tools.map(tool=>tool.name),names);
    assert.ok(tools.every(tool=>tool.inputSchema.additionalProperties===false && tool.annotations.readOnlyHint===!["run_test","run_connection_test"].includes(tool.name)));
    assert.equal((await call('get_status')).roundtrip,'untested');
    const status = await call('run_connection_test',{});
    assert.ok(status.paired);
    assert.equal(status.roundtrip,'passed');
    assert.equal(status.target,'untested');
    assert.equal(status.installation,'untested');
    const catalog = await call('list_profiles');
    assert.deepEqual(catalog.profiles,cli('list_profiles').profiles);
    assert.ok(catalog.profiles.every(p=>p.device==='untested' && p.access==='read'));
    assert.ok(catalog.profiles.some(p=>p.event==='de.fxde84.fxtest.discord.cards.start'));
    assert.equal(cli('run_connection_test',{}).roundtrip,'passed');
  });
}

test('MCP04 · Bericht ist auf Prozess, Alter, Anzahl und Größe begrenzt',async t=>{
  const a = await connect();
  t.after(a.close);
  const b = await connect('ok',true);
  t.after(b.close);
  const {report} = await a.call('run_test',{testId:'D01'});
  assert.equal(report.outcome,'passed');
  assert.ok(report.durationMs>=0);
  assert.deepEqual((await a.call('get_test_report',{reportId:report.reportId})).report,report);
  assert.equal((await b.call('get_test_report',{reportId:report.reportId})).error,'report-not-found');
  assert.equal((await a.call('get_test_report',{reportId:randomUUID()})).error,'report-not-found');
  // Beide Prozesse gleichzeitig über ihre Kapazität hinaus füllen.
  // Der erste Bericht von a liegt bereits vor, b beginnt leer.
  const left=[report], right=[];
  for (let i=0;i<=limits.capacity;i++) {
    const [x,y]=await Promise.all([a.call('run_test',{testId:'M01'}),b.call('run_test',{testId:'O05'})]);
    assert.equal(x.report.outcome,'passed');
    assert.equal(y.report.outcome,'mismatch');
    left.push(x.report);
    right.push(y.report);
  }
  assert.equal(new Set([...left,...right].map(r=>r.reportId)).size,left.length+right.length);
  async function checkStore(own,other,records) {
    for (const [i,item] of records.entries()) {
      const request={reportId:item.reportId};
      const [local,foreign]=await Promise.all([
        own.call('get_test_report',request),other.call('get_test_report',request)
      ]);
      if (i<records.length-limits.capacity) assert.equal(local.error,'report-not-found');
      else assert.deepEqual(local.report,item);
      assert.equal(foreign.error,'report-not-found');
      assert.equal(foreign.report,undefined);
    }
  }
  await checkStore(a,b,left);
  await checkStore(b,a,right);
  let ms = 0;
  const store = reports(()=>ms);
  const {reportId} = store.save({});
  for (let i=0;i<limits.capacity;i++) store.save({});
  assert.equal(store.get(reportId),undefined);
  assert.throws(()=>store.save({large:'x'.repeat(limits.maxBytes)}));
  const service = await createService('--simulation','ok',()=>ms);
  t.after(service.close);
  const saved = await service.call('run_test',{testId:'D01'});
  ms = limits.ttlMs;
  assert.equal((await service.call('get_test_report',{reportId:saved.report.reportId})).error,'report-not-found');
});

test('MCP05 · vor jedem Brückenaufruf sperren, auch in Ketten und Fehlerausgaben',async t=>{
  const server = await connect();
  t.after(server.close);
  const service = await createService('--simulation');
  t.after(service.close);
  for (const [name,args,code] of [
    ['get_states',{profile:'discord.target'},'permission-denied'],
    ['get_states',{profile:'discord.return',confirm:true},'permission-denied'],
    ['get_states',{profile:'PRIVATE_MARKER'},'unknown-profile'],
    ['get_states',{profile:'discord.status',url:'PRIVATE_MARKER'},'invalid-input'],
    ['get_states',{profile:['discord.target']},'invalid-input'],
    ['get_states',{profile:{toString:'PRIVATE_MARKER'}},'invalid-input'],
    ['get_status',{roundtrip:true},'invalid-input'],
    ['get_status',{roundtrip:'true'},'invalid-input'],
    ['run_test',{testId:'D01',tests:[{profile:'discord.target'}]},'invalid-input'],
    ['run_test',{testId:'discord.return'},'invalid-input'],
    ['get_test_report',{reportId:'../PRIVATE_MARKER'},'invalid-input'],
    ['trigger_action',{confirm:true},'permission-denied']
  ]) {
    for (const call of [service.call,server.call]) {
      const result = await call(name,args);
      assert.equal(result.error,code);
      assert.doesNotMatch(JSON.stringify(result),/PRIVATE_MARKER|secret|ticket|session.json/);
    }
  }
  assert.equal(service.calls,0);
  assert.equal(cli('get_states',{profile:'discord.target'}).error,'permission-denied');
});

test('MCP06 · fehlende Sitzung und fester Startmodus',async t=>{
  const server = await connect('offline');
  t.after(server.close);
  const status = await server.call('run_connection_test',{});
  assert.equal(status.error,'bridge-offline');
  assert.equal(status.paired,false);
  assert.equal(status.roundtrip,'untested');
  assert.equal((await server.call('run_test',{testId:'D01'})).error,'bridge-offline');
  for (const args of [[],['--live'],['--simulation','PRIVATE_MARKER']]) {
    const proc = spawnSync(process.execPath,['mcp.cjs',...args],{encoding:'utf8',timeout:3000,windowsHide:true});
    assert.equal(proc.status,1);
    assert.equal(proc.stdout,'');
    assert.doesNotMatch(proc.stderr,/PRIVATE_MARKER|secret|ticket|session.json/);
  }
});

test('MCP07 · belegte Brücke, Abbruch, Schließen und neuer Prozess',async t=>{
  const server = await connect('missing');
  t.after(server.close);
  const controller = new AbortController();
  const args = {profile:'discord.status'};
  const pending = server.call('get_states',args,{signal:controller.signal});
  assert.equal((await server.call('get_states',args)).error,'busy');
  controller.abort();
  await assert.rejects(pending);
  await wait(60);
  assert.equal((await server.call('get_status')).paired,true);
  const interrupted = server.call('get_states',args);
  const rejected = assert.rejects(interrupted);
  await wait(25);
  await server.close();
  await rejected;
  const fresh = await connect();
  t.after(fresh.close);
  assert.equal((await fresh.call('get_states',args)).state.name,args.profile);
});
