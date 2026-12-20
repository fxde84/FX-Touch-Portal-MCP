'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const childProcess = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const {setTimeout:wait} = require('node:timers/promises');
const {Client} = require('@modelcontextprotocol/client');
const {StdioClientTransport} = require('@modelcontextprotocol/client/stdio');
const {version} = require('../../package.json');
const {select} = require('../../apps/mcp-server/index.cjs');
const {createMode,createService} = require('./service.cjs');

const mode = 'fachmodule-simulation';
const python = process.env.FX_TP_PYTHON || 'python';
const root = path.resolve(__dirname,'../..');
const names = ['get_status','run_connection_test','get_tool_status','get_page_state',
  'validate_page_package','get_capabilities'];
const oldModes = [
  ['--simulation',['get_status','run_connection_test','list_profiles','get_states','run_test','get_test_report']],
  ['--jobs-simulation',['submit_job','get_job','cancel_job']],
  ['--ausrichtung-simulation',['get_orientation','simulate_orientation','simulate_native_switch']],
  ['--ausrichtung-live',['get_orientation']],
  ['--live-rundlauf',['get_status','run_connection_test']],
  ['--host-rundlauf',['get_status','run_connection_test']]
];
const fail = error => ({valid:false,error});

function envelope(result) {
  assert.equal(result.source,'simulation');
  assert.equal(result.mode,mode);
  assert.equal(new Date(result.receivedAt).toISOString(),result.receivedAt);
  const {source,mode:actualMode,receivedAt,...body} = result;
  return body;
}

function assessment(result,tool,connection='untested',availability='present',reason=null) {
  assert.equal(result.valid,true);
  assert.deepEqual(result.assessment,{tool,source:'simulation',mode,version,
    availability,access:'unknown',connection,reason});
}

async function connect(t,interpreter=python,modern=false) {
  const transport = new StdioClientTransport({command:process.execPath,
    args:['mcp.cjs','--'+mode],cwd:root,env:{FX_TP_PYTHON:interpreter},stderr:'pipe'});
  const client = new Client({name:'fx-fachmodul-pruefung',version:'1.0.0'},
    modern ? {versionNegotiation:{mode:'auto'}} : {});
  let errors = 0, closed = false;
  transport.stderr.on('data',()=>errors++);
  client.onerror = ()=>errors++;
  await client.connect(transport,{timeout:5000});
  assert.equal(client.getProtocolEra(),modern?'modern':'legacy');
  async function call(name,args={},options={}) {
    const result = await client.callTool({name,arguments:args},{timeout:15000,...options});
    const body = result.structuredContent;
    assert.ok(body);
    assert.equal(Boolean(result.isError),Boolean(body.error));
    assert.deepEqual(JSON.parse(result.content[0].text),body);
    envelope(body);
    return body;
  }
  async function close() {
    if (closed) return;
    closed = true;
    await client.close();
    assert.equal(errors,0);
  }
  t.after(close);
  return {client,transport,call,close};
}

test('K02 · genau ein Startargument und unveränderte frühere Modusangebote', () => {
  const selected = select(['--'+mode]);
  assert.deepEqual(selected.tools.map(tool=>tool.name),names);
  for (const extra of ['ok','--simulation','--live-rundlauf','']) {
    assert.throws(()=>select(['--'+mode,extra]));
    const result = childProcess.spawnSync(process.execPath,['mcp.cjs','--'+mode,extra],
      {cwd:root,encoding:'utf8',timeout:5000,windowsHide:true});
    assert.equal(result.status,1);
    assert.equal(result.stdout,'');
  }
  for (const [option,expected] of oldModes) {
    assert.deepEqual(select([option]).tools.map(tool=>tool.name),expected);
  }
});

test('K02 · bisherige stdio-Werkzeugkataloge ohne Verbindungsaufrufe', async () => {
  for (const [option,expected] of oldModes) {
    const transport = new StdioClientTransport({command:process.execPath,
      args:['mcp.cjs',option],cwd:root,stderr:'pipe'});
    const client = new Client({name:'fx-katalog-pruefung',version:'1.0.0'});
    let errors=0;
    transport.stderr.on('data',()=>errors++);
    client.onerror=()=>errors++;
    try {
      await client.connect(transport,{timeout:5000});
      const {tools} = await client.listTools();
      assert.deepEqual(tools.map(tool=>tool.name),[...expected,'get_capabilities']);
      const result = await client.callTool({name:'get_capabilities',arguments:{}});
      assert.equal(result.structuredContent.mode,option.slice(2));
      assert.equal(result.structuredContent.connection,'untested');
      assert.equal(result.structuredContent.version,version);
      assert.deepEqual(result.structuredContent.tools.map(tool=>tool.name),[...expected,'get_capabilities']);
    } finally {
      await client.close();
      assert.equal(errors,0);
    }
  }
});

test('K02 · Katalog, Bewertung, Seitenmodell und ungültige Aufrufe öffnen keinen Dienst', async t => {
  const selected = createMode();
  const spawn = t.mock.method(childProcess,'spawn',()=>{ throw Error('unexpected child'); });
  let opens = 0;
  const service = createService(selected.inspect,()=>{ opens++; throw Error('unexpected backend'); });
  t.after(()=>service.close());
  assert.deepEqual(selected.inspect({}).tools.map(tool=>tool.name),names);
  assert.deepEqual(envelope(selected.inspect({extra:true})),fail('invalid-input'));
  const status = await service.call('get_tool_status',{tool:'get_status'});
  assessment(status,'get_status');
  assert.equal(status.evidence,null);
  assert.equal((await service.call('get_page_state',{scenario:'startup'})).valid,true);
  assert.deepEqual(envelope(await service.call('run_connection_test',{fault:'ok'})),fail('invalid-input'));
  assert.deepEqual(envelope(await service.call('validate_page_package',{scenario:'matching',path:'x'})),fail('invalid-input'));
  assert.deepEqual(envelope(await service.call('get_states',{})),fail('permission-denied'));
  const controller = new AbortController();
  controller.abort();
  assert.deepEqual(envelope(await service.call('get_status',{},controller.signal)),fail('cancelled'));
  assert.deepEqual(envelope(await service.call('validate_page_package',{scenario:'matching'},controller.signal)),fail('cancelled'));
  assert.equal(opens,0);
  assert.equal(spawn.mock.callCount(),0);
});

test('K02 · echtes stdio, vollständiger Katalog und alle sechs Windows- sowie fünf Paketfälle', async t => {
  const server = await connect(t);
  const info = await server.call('get_capabilities');
  assert.equal(info.valid,true);
  assert.equal(info.version,version);
  assert.equal(info.connection,'untested');
  const {tools} = await server.client.listTools();
  assert.deepEqual(tools.map(tool=>tool.name),names);
  assert.deepEqual(info.tools,tools.map(tool=>({name:tool.name,readOnly:tool.annotations.readOnlyHint})));
  assert.ok(tools.every(tool=>tool.inputSchema.additionalProperties===false &&
    tool.annotations.readOnlyHint===(tool.name!=='run_connection_test') && tool.annotations.openWorldHint===false));
  for (const tool of names) {
    const status = await server.call('get_tool_status',{tool});
    assessment(status,tool);
    assert.equal(status.evidence,null);
  }

  const windows = [
    ['before-info','awaiting-info'],['startup','paired'],['assigned-change','paired'],
    ['unassigned-change','paired'],['disconnected','disconnected'],['reconnected','paired']
  ];
  const pageStates = {};
  for (const [scenario,connection] of windows) {
    const result = await server.call('get_page_state',{scenario});
    assert.equal(result.valid,true);
    assert.equal(result.scenario,scenario);
    assert.equal(result.state.connection,connection);
    assert.equal(result.state.editor,'unknown');
    assert.equal(result.state.display,'unknown');
    assert.doesNotMatch(JSON.stringify(result),/synthetic-device-|tpDeviceId|deviceId|deviceIp|deviceName/);
    pageStates[scenario] = result.state;
  }
  assert.equal(pageStates['before-info'].latestChange,null);
  assert.equal(pageStates.startup.info.main.infoPath.validity,'unknown');
  assert.equal(pageStates.startup.info.secondary.status,'reported-empty');
  assert.equal(pageStates['assigned-change'].latestChange.association.role,'secondary-1');
  assert.equal(pageStates['assigned-change'].info.secondary.devices[0].infoPath.validity,'superseded');
  assert.equal(pageStates['unassigned-change'].latestChange.association.role,null);
  assert.equal(pageStates['unassigned-change'].info.main.infoPath.validity,'uncertain');
  assert.equal(pageStates.disconnected.info,null);
  assert.equal(pageStates.disconnected.latestChange,null);
  assert.equal(pageStates.reconnected.latestChange,null);
  assert.equal(pageStates.reconnected.info.secondary.devices.length,1);
  assert.equal(pageStates.reconnected.info.secondary.devices[0].infoPath.value,'\\probe\\B.tml');
  assert.deepEqual((await server.call('get_page_state',{scenario:'assigned-change'})).state,pageStates['assigned-change']);

  for (const [scenario,status] of [['matching','passend'],['missing','fehlend'],['foreign','fremd'],['unknown','unbekannt']]) {
    const result = await server.call('validate_page_package',{scenario});
    assert.equal(result.valid,true);
    assert.equal(result.scenario,scenario);
    assert.equal(result.report.status,status);
    assert.deepEqual(result.report.seiten,['\\FX S01 Hoch.tml','\\FX S01 Quer.tml']);
    assert.equal(result.report.werte.length,9);
  }
  assert.deepEqual(envelope(await server.call('validate_page_package',{scenario:'invalid-raster'})),fail('invalid-package'));
  const untested = await server.call('get_tool_status',{tool:'get_status'});
  assessment(untested,'get_status');
  assert.equal(untested.evidence,null);

  const status = await server.call('get_status');
  assert.equal(status.valid,true);
  assert.equal(status.version,version);
  assert.equal(status.paired,true);
  assert.equal(status.roundtrip,'untested');
  const afterStatus = await server.call('get_tool_status',{tool:'get_page_state'});
  assessment(afterStatus,'get_page_state','paired');
  assert.deepEqual(afterStatus.evidence,{tool:'get_status',receivedAt:status.receivedAt});

  const roundtrip = await server.call('run_connection_test');
  assert.equal(roundtrip.valid,true);
  assert.equal(roundtrip.version,version);
  assert.equal(roundtrip.paired,true);
  assert.equal(roundtrip.roundtrip,'passed');
  await server.call('get_page_state',{scenario:'disconnected'});
  await server.call('validate_page_package',{scenario:'invalid-raster'});
  const afterRoundtrip = await server.call('get_tool_status',{tool:'create_page'});
  assessment(afterRoundtrip,'create_page','roundtrip-passed','missing');
  assert.deepEqual(afterRoundtrip.evidence,{tool:'run_connection_test',receivedAt:roundtrip.receivedAt});
  assert.equal((await server.call('get_capabilities')).connection,'untested');

  const other = await connect(t,python,true);
  assert.deepEqual((await other.client.listTools()).tools.map(tool=>tool.name),names);
  const otherStatus = await other.call('get_tool_status',{tool:'get_status'});
  assessment(otherStatus,'get_status');
  assert.equal(otherStatus.evidence,null);
  await other.call('get_status');
  assessment(await other.call('get_tool_status',{tool:'get_status'}),'get_status','paired');
  assert.deepEqual((await server.call('get_tool_status',{tool:'get_status'})).evidence,afterRoundtrip.evidence);
});

test('K02 · echte stdio-Sperren und fehlender Interpreter ohne fremde Ausgaben', async t => {
  const missing = path.join(__dirname,'fehlender-k02-interpreter.exe');
  assert.equal(fs.existsSync(missing),false);
  const server = await connect(t,missing);
  assert.equal((await server.call('get_capabilities')).valid,true);
  for (const [name,args] of [
    ['get_capabilities',{unknown:true}],['get_status',{roundtrip:true}],['run_connection_test',{fault:'offline'}],
    ['get_tool_status',{tool:'get_status',evidence:{PRIVATE_MARKER:true}}],['get_tool_status',{tool:''}],
    ['get_tool_status',{tool:'A'.repeat(65)}],['get_tool_status',{tool:'get-status'}],
    ['get_tool_status',{tool:'get_status\n'}],['get_tool_status',{tool:'é'}],['get_tool_status',{tool:42}],
    ['get_tool_status',{}],['get_page_state',{scenario:'Startup'}],['get_page_state',{scenario:'startup',deviceId:'PRIVATE_MARKER'}],
    ['validate_page_package',{scenario:'../PRIVATE_MARKER'}],['validate_page_package',{scenario:'matching',path:'PRIVATE_MARKER'}],
    ['validate_page_package',{scenario:'matching',env:{FX_TP_PYTHON:'PRIVATE_MARKER'}}]
  ]) {
    assert.deepEqual(envelope(await server.call(name,args)),fail('invalid-input'));
  }
  for (const name of ['get_states','submit_job','get_orientation','create_page','constructor','__proto__','PRIVATE_MARKER']) {
    assert.deepEqual(envelope(await server.call(name)),fail('permission-denied'));
  }
  for (const tool of ['GET_STATUS','x'.repeat(64)]) assessment(await server.call('get_tool_status',{tool}),tool,'untested','missing');
  assert.equal((await server.call('get_page_state',{scenario:'startup'})).valid,true);
  assert.deepEqual(envelope(await server.call('validate_page_package',{scenario:'matching'})),fail('package-check-failed'));
  const status = await server.call('get_tool_status',{tool:'get_status'});
  assessment(status,'get_status');
  assert.equal(status.evidence,null);
});

test('K02 · echte parallele stdio-Aufrufe, Busy, Abbruch und Wiederanlauf', async t => {
  const server = await connect(t);
  const [packet,page,probe,toolStatus,inventory] = await Promise.all([
    server.call('validate_page_package',{scenario:'matching'}),
    server.call('get_page_state',{scenario:'startup'}),server.call('get_status'),
    server.call('get_tool_status',{tool:'get_status'}),server.call('get_capabilities')
  ]);
  assert.equal(packet.report.status,'passend');
  for (const result of [page,probe,toolStatus]) assert.deepEqual(envelope(result),fail('busy'));
  assert.equal(inventory.valid,true);
  const controller = new AbortController();
  const pending = server.call('validate_page_package',{scenario:'matching'},{signal:controller.signal});
  const rejected = assert.rejects(pending);
  assert.deepEqual(envelope(await server.call('get_page_state',{scenario:'startup'})),fail('busy'));
  controller.abort();
  await rejected;
  let next;
  for (let i=0;i<100;i++) {
    next = await server.call('get_tool_status',{tool:'get_status'});
    if (next.error !== 'busy') break;
    await wait(10);
  }
  assessment(next,'get_status');
  assert.equal(next.evidence,null);
  assert.equal((await server.call('validate_page_package',{scenario:'matching'})).report.status,'passend');
});

test('K02 · stdio-Ende während Paketprüfung beendet die Serversitzung', async t => {
  const server = await connect(t);
  assert.equal((await server.call('get_status')).paired,true);
  const pid = server.transport.pid;
  assert.ok(pid);
  const pending = server.call('validate_page_package',{scenario:'matching'});
  const rejected = assert.rejects(pending);
  assert.deepEqual(envelope(await server.call('get_page_state',{scenario:'startup'})),fail('busy'));
  await server.close();
  await rejected;
  assert.throws(()=>process.kill(pid,0),{code:'ESRCH'});
});

test('K02 · Fehler einer selbst beobachteten Probe und erneuter Verbindungsversuch', async t => {
  let opens=0, closes=0;
  const selected = createMode();
  const service = createService(selected.inspect,async (argument,fault)=>{
    assert.equal(argument,'--simulation');
    assert.equal(fault,'ok');
    if (++opens===1) throw Error('PRIVATE_REASON');
    return {call:async()=>({source:'simulation',mode:'simulation',version,paired:true,roundtrip:'untested'}),
      close:()=>{closes++;}};
  });
  t.after(()=>service.close());
  const failure = await service.call('get_status',{});
  assert.deepEqual(envelope(failure),{...fail('bridge-offline'),version});
  const failed = await service.call('get_tool_status',{tool:'get_status'});
  assessment(failed,'get_status','failed','present','bridge-offline');
  assert.deepEqual(failed.evidence,{tool:'get_status',receivedAt:failure.receivedAt});
  assert.equal((await service.call('get_status',{})).valid,true);
  assessment(await service.call('get_tool_status',{tool:'get_status'}),'get_status','paired');
  assert.equal(opens,2);
  await service.close();
  await service.close();
  assert.equal(closes,1);
  assert.deepEqual(envelope(await service.call('get_status',{})),fail('cancelled'));
});

test('K02 · explizite Probenfehler und ungültige Erfolgsantworten bleiben unterscheidbar', async t => {
  const normal = {source:'simulation',mode:'simulation',version,paired:true,roundtrip:'passed'};
  const responses = [
    {...normal,valid:'false'},{...normal,source:'foreign'},{...normal,mode:'foreign'},
    {...normal,version:'0.0.0'},{...normal,valid:false,error:'PRIVATE_REASON'},
    {...normal,roundtrip:'failed',valid:false,error:'timeout'}
  ];
  const service = createService(createMode().inspect,async()=>({
    call:async()=>responses.shift(),close:()=>{}
  }));
  t.after(()=>service.close());
  for (let i=0;i<5;i++) {
    assert.deepEqual(envelope(await service.call('run_connection_test',{})),{...fail('invalid-state'),version});
    assessment(await service.call('get_tool_status',{tool:'get_status'}),'get_status','unknown');
  }
  const timeout = await service.call('run_connection_test',{});
  assert.equal(timeout.valid,false);
  assert.equal(timeout.error,'timeout');
  assert.equal(timeout.roundtrip,'failed');
  const observed = await service.call('get_tool_status',{tool:'get_status'});
  assessment(observed,'get_status','failed','present','timeout');
  assert.deepEqual(observed.evidence,{tool:'run_connection_test',receivedAt:timeout.receivedAt});
});

test('K02 · abgebrochene ausgeführte Probe liefert den Abbruchbefund und wird freigegeben', async t => {
  let started;
  const ready = new Promise(resolve=>{started=resolve;});
  let calls=0;
  const service = createService(createMode().inspect,async()=>({
    call:async (_tool,_args,signal)=>{
      const body = {source:'simulation',mode:'simulation',version,paired:true,roundtrip:'untested'};
      if (++calls===1) {
        const cancelled = new Promise(resolve=>signal.addEventListener('abort',resolve,{once:true}));
        started();
        await cancelled;
        return {...body,valid:false,error:'cancelled'};
      }
      return body;
    },close:()=>{}
  }));
  t.after(()=>service.close());
  const controller = new AbortController();
  const pending = service.call('get_status',{},controller.signal);
  await ready;
  assert.deepEqual(envelope(await service.call('get_tool_status',{tool:'get_status'})),fail('busy'));
  controller.abort();
  const aborted = await pending;
  assert.equal(aborted.valid,false);
  assert.equal(aborted.error,'cancelled');
  assert.equal(aborted.paired,true);
  const observed = await service.call('get_tool_status',{tool:'get_status'});
  assessment(observed,'get_status','unknown');
  assert.deepEqual(observed.evidence,{tool:'get_status',receivedAt:aborted.receivedAt});
  assert.equal((await service.call('get_status',{})).valid,true);
  assessment(await service.call('get_tool_status',{tool:'get_status'}),'get_status','paired');
});

test('K02 · Close während verzögertem Öffnen beendet den Dienst ohne Rundlauf', async () => {
  const selected = createMode();
  let open, calls=0, closes=0;
  const opening = new Promise(resolve=>{open=resolve;});
  const service = createService(selected.inspect,()=>opening);
  const pending = service.call('run_connection_test',{});
  assert.deepEqual(envelope(await service.call('get_status',{})),fail('busy'));
  const closing = service.close();
  open({call:()=>{calls++;},close:()=>{closes++;}});
  assert.deepEqual(envelope(await pending),{...fail('cancelled'),version});
  await closing;
  assert.equal(calls,0);
  assert.equal(closes,1);
});

test('K02 · Close eines laufenden Paketadapters beendet das Kind und entfernt seine Dateien', {timeout:15000}, async t => {
  const realSpawn = childProcess.spawn;
  let ready, child, folder, exited=false;
  const started = new Promise(resolve=>{ready=resolve;});
  t.mock.method(childProcess,'spawn',(_file,_args,options)=>{
    folder = options.cwd;
    child = realSpawn(python,['-I','-B','-c',
      'from pathlib import Path; import time; Path("marker").touch(); print("ready",flush=True); time.sleep(60)'],options);
    child.stdout.once('data',ready);
    child.once('close',()=>{exited=true;});
    return child;
  });
  const service = createMode().createService();
  t.after(()=>service.close());
  const pending = service.call('validate_page_package',{scenario:'matching'});
  await started;
  assert.equal(fs.existsSync(path.join(folder,'marker')),true);
  const closing = service.close();
  assert.deepEqual(envelope(await pending),fail('cancelled'));
  await closing;
  assert.equal(exited,true);
  assert.equal(fs.existsSync(folder),false);
});
