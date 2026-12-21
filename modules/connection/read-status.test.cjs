'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {spawnSync} = require('node:child_process');
const {setTimeout:wait} = require('node:timers/promises');
const {Client} = require('@modelcontextprotocol/client');
const {StdioClientTransport} = require('@modelcontextprotocol/client/stdio');
const {version} = require('../../package.json');
const {id} = require('../../apps/touch-portal-plugin/fxtest/core.cjs');
const {select} = require('../../apps/mcp-server/index.cjs');
const {fixture} = require('../../experiments/background/mcp-test.cjs');
const {createMode} = require('./read-status.cjs');

const mode = 'verbindungsstatus-live';
const names = ['get_status','get_tool_status','get_capabilities'];
const root = path.resolve(__dirname,'../..');

function safe(response) {
  assert.doesNotMatch(JSON.stringify(response),/PRIVATE_MARKER|session\.json|secret|127\.0\.0\.1|[a-f0-9]{48}/i);
  assert.equal(response.source,'r002');
  assert.equal(response.mode,mode);
  assert.equal(response.version,version);
  assert.equal(new Date(response.receivedAt).toISOString(),response.receivedAt);
}

function assessment(result,tool,connection='untested',availability='present',reason=null) {
  safe(result);
  assert.equal(result.valid,true);
  assert.deepEqual(result.assessment,{tool,source:'r002',mode,version,availability,access:'unknown',connection,reason});
  assert.equal(result.currentConnection,'unknown');
}

function observed(result,response) {
  assert.deepEqual(result.evidence,{tool:'get_status',receivedAt:response.receivedAt,scope:'historical'});
}

function status(response,series=1,sequence=1) {
  safe(response);
  assert.deepEqual(response,{
    source:'r002',mode,receivedAt:response.receivedAt,version,
    revision:'host-r002',series,sequence,component:id,manifest:2,api:10,
    valid:true,paired:true,roundtrip:'untested',target:'untested',tablet:'untested'
  });
}

test('K03 · ausschließlich drei lesende Werkzeuge und strikte Parameter', async t => {
  let opens=0;
  const selected = createMode(()=>{opens++; throw Error('unexpected');});
  assert.deepEqual(select(['--'+mode]).tools.map(tool=>tool.name),names);
  assert.deepEqual(selected.tools.map(tool=>tool.name),names);
  assert.ok(selected.tools.every(tool=>tool.annotations.readOnlyHint &&
    tool.inputSchema.additionalProperties===false && tool.annotations.openWorldHint===false));
  assert.deepEqual(Object.keys(selected.tools[0].inputSchema.properties),['series']);
  for (const extra of ['','ok','--simulation','--host-rundlauf']) assert.throws(()=>select(['--'+mode,extra]));

  const info = selected.inspect({});
  safe(info);
  assert.equal(info.connection,'untested');
  assert.deepEqual(info.tools,names.map(name=>({name,readOnly:true})));
  assert.equal(selected.inspect({path:'PRIVATE_MARKER'}).error,'invalid-input');
  const service = await selected.createService();
  t.after(()=>service.close());
  for (const tool of names) {
    const result = await service.call('get_tool_status',{tool});
    assessment(result,tool);
    assert.equal(result.evidence,null);
  }
  for (const tool of ['run_connection_test','get_states','get_page_state','GET_STATUS','x'.repeat(64)]) {
    assessment(await service.call('get_tool_status',{tool}),tool,'untested','missing');
    assert.equal((await service.call(tool,{})).error,'permission-denied');
  }
  for (const args of [{tool:''},{tool:'a'.repeat(65)},{tool:'a\n'},{tool:'get-status'},
    {tool:'get_status',evidence:{paired:true}},{tool:'get_status',path:'PRIVATE_MARKER'},{}]) {
    assert.equal((await service.call('get_tool_status',args)).error,'invalid-input');
  }
  for (const args of [{roundtrip:true},{confirm:true},{profile:'ping'},{path:'PRIVATE_MARKER'},
    {series:0},{series:-1},{series:'1'},{series:1.5},{series:null},{series:Number.MAX_SAFE_INTEGER+1}]) {
    assert.equal((await service.call('get_status',args)).error,'invalid-input');
  }
  assert.equal((await service.call('get_status',{series:2})).error,'invalid-series');
  const controller = new AbortController();
  controller.abort();
  assert.equal((await service.call('get_status',{},controller.signal)).error,'cancelled');
  assert.equal((await service.call('get_tool_status',{tool:'get_status'})).evidence,null);
  assert.equal(opens,0);
});

test('K03 · Hostgrenzen, nur health, historischer Befund und getrennte Serien', async t => {
  let clock=0;
  const calls = [], bindings = [];
  const selected = createMode(binding=>{
    bindings.push(binding);
    return async name=>{calls.push(name); return {paired:true};};
  },()=>clock);
  const service = await selected.createService();
  t.after(()=>service.close());
  let last;
  for (let sequence=1;sequence<=5;sequence++) {
    const response = await service.call('get_status',{});
    status(response,1,sequence);
    last = response;
    const read = await service.call('get_tool_status',{tool:'get_status'});
    assessment(read,'get_status','paired');
    observed(read,response);
    assert.equal(calls.length,sequence);
    if (sequence<5) {
      assert.equal((await service.call('get_status',{})).error,'rate-limit');
      observed(await service.call('get_tool_status',{tool:'get_status'}),last);
      clock+=5000;
    }
  }
  const limited = await service.call('get_status',{});
  assert.equal(limited.error,'limit');
  assert.equal(limited.nextSeries,2);
  assert.equal((await service.call('get_status',{series:2})).error,'rate-limit');
  observed(await service.call('get_tool_status',{tool:'get_status'}),last);
  clock=60000;
  const historical = await service.call('get_tool_status',{tool:'get_status'});
  assessment(historical,'get_status','paired');
  observed(historical,last);
  assert.equal(calls.length,5);
  const next = await service.call('get_status',{series:2});
  status(next,2,1);
  const missing = await service.call('get_tool_status',{tool:'run_connection_test'});
  assessment(missing,'run_connection_test','paired','missing');
  observed(missing,next);
  assert.deepEqual(calls,Array(6).fill('health'));
  assert.equal(bindings.length,2);
  assert.equal(bindings[0],bindings[1]);
  const separate = await selected.createService();
  t.after(()=>separate.close());
  const reset = await separate.call('get_tool_status',{tool:'get_status'});
  assessment(reset,'get_status');
  assert.equal(reset.evidence,null);
});

for (const [label,reply,error,connection,reason] of [
  ['Abbruch der Gegenstelle',()=>{throw Error('PRIVATE_MARKER');},'bridge-offline','failed','bridge-offline'],
  ['Zeitüberschreitung',()=>({error:'timeout'}),'timeout','failed','timeout'],
  ['ungültig zusätzlicher Rückgabewert',()=>({paired:true,extra:'PRIVATE_MARKER'}),'invalid-state','unknown',null],
  ['ungültiger Typ',()=>({paired:'true'}),'invalid-state','unknown',null],
  ['ungekoppelte Antwort',()=>({paired:false}),'invalid-state','unknown',null],
  ['fremder Fehler',()=>({error:'PRIVATE_MARKER'}),'invalid-state','unknown',null],
  ['belegte Gegenstelle',()=>({error:'busy'}),'busy','unknown',null],
  ['veraltete Antwort',()=>({error:'stale-ticket'}),'stale-ticket','unknown',null]
]) {
  test(`K03 · ${label} ersetzt vorherigen positiven Befund`, async t => {
    let clock=0, calls=0;
    const service = await createMode(()=>async name=>{
      assert.equal(name,'health');
      return ++calls===1 ? {paired:true} : reply();
    },()=>clock).createService();
    t.after(()=>service.close());
    status(await service.call('get_status',{}));
    clock=5000;
    const failure = await service.call('get_status',{});
    safe(failure);
    assert.equal(failure.valid,false);
    assert.equal(failure.error,error);
    assert.equal(failure.paired,false);
    assert.equal(failure.roundtrip,'untested');
    const read = await service.call('get_tool_status',{tool:'get_status'});
    assessment(read,'get_status',connection,'present',reason);
    observed(read,failure);
    assert.equal((await service.call('get_status',{})).error,'cancelled');
    observed(await service.call('get_tool_status',{tool:'get_status'}),failure);
    assert.equal(calls,2);
  });
}

for (const how of ['caller','close']) {
  test(`K03 · belegte Abfrage und Abbruch durch ${how}`, async t => {
    let ready;
    const started = new Promise(resolve=>{ready=resolve;});
    let calls=0;
    const selected = createMode(()=>async (name,signal)=>{
      assert.equal(name,'health');
      calls++;
      ready();
      await wait(60000,null,{signal});
      return {paired:true};
    },()=>0);
    const service = await selected.createService();
    t.after(()=>service.close());
    const controller = new AbortController();
    const pending = service.call('get_status',{},controller.signal);
    await started;
    assert.equal((await service.call('get_status',{})).error,'busy');
    assert.equal((await service.call('get_tool_status',{tool:'get_status'})).error,'busy');
    assert.equal(selected.inspect({}).connection,'untested');
    const closing = how==='close' ? service.close() : (controller.abort(),undefined);
    const aborted = await pending;
    assert.equal(aborted.valid,false);
    assert.equal(aborted.error,'cancelled');
    assert.equal(aborted.paired,false);
    if (how==='caller') {
      const read = await service.call('get_tool_status',{tool:'get_status'});
      assessment(read,'get_status','unknown');
      observed(read,aborted);
    } else await closing;
    assert.equal((await service.call('get_status',{})).error,'cancelled');
    assert.equal(calls,1);
  });
}

async function connect(env,modern=false) {
  const transport = new StdioClientTransport({command:process.execPath,args:[path.join(root,'mcp.cjs'),'--'+mode],
    cwd:root,env,stderr:'pipe'});
  const client = new Client({name:'fx-status-pruefung',version:'1.0.0'},modern?{versionNegotiation:{mode:'auto'}}:{});
  let errors=0;
  transport.stderr.on('data',()=>errors++);
  client.onerror=()=>errors++;
  await client.connect(transport,{timeout:5000});
  assert.equal(client.getProtocolEra(),modern?'modern':'legacy');
  async function call(name,args={}) {
    const result = await client.callTool({name,arguments:args},{timeout:8000});
    assert.deepEqual(JSON.parse(result.content[0].text),result.structuredContent);
    assert.equal(Boolean(result.isError),Boolean(result.structuredContent.error));
    assert.doesNotMatch(JSON.stringify(result),/PRIVATE_MARKER|session\.json|secret|127\.0\.0\.1|[a-f0-9]{48}/i);
    return result.structuredContent;
  }
  async function close() {
    await client.close();
    assert.equal(errors,0);
    assert.equal(transport.pid,null);
  }
  return {client,call,close};
}

test('K03 · echtes stdio nur mit künstlichem r002-Profil und Verlust der Testsitzung', {timeout:20000}, async () => {
  await fixture('ok',async ({sim,env,session})=>{
    for (const extra of ['ok','--simulation','--host-rundlauf']) {
      const child = spawnSync(process.execPath,['mcp.cjs','--'+mode,extra],
        {env:{...process.env,...env},cwd:root,encoding:'utf8',timeout:5000,windowsHide:true});
      assert.equal(child.status,1);
      assert.equal(child.stdout,'');
    }
    const server = await connect(env);
    try {
      const {tools} = await server.client.listTools();
      assert.deepEqual(tools.map(tool=>tool.name),names);
      const info = await server.call('get_capabilities');
      assert.deepEqual(info.tools,tools.map(tool=>({name:tool.name,readOnly:true})));
      assert.equal(info.connection,'untested');
      for (const name of ['run_connection_test','trigger_action','get_page_state','get_states','PRIVATE_MARKER']) {
        assert.equal((await server.call(name)).error,'permission-denied');
      }
      for (const [name,args] of [['get_capabilities',{x:1}],['get_status',{confirm:true}],
        ['get_status',{path:'PRIVATE_MARKER'}],['get_tool_status',{tool:'get_status',evidence:{paired:true}}],
        ['get_tool_status',{tool:'get-status'}]]) {
        assert.equal((await server.call(name,args)).error,'invalid-input');
      }
      const before = await server.call('get_tool_status',{tool:'run_connection_test'});
      assessment(before,'run_connection_test','untested','missing');
      assert.equal(before.evidence,null);
      const first = await server.call('get_status');
      status(first);
      observed(await server.call('get_tool_status',{tool:'get_status'}),first);

      const second = await connect(env,true);
      try {
        const independent = await second.call('get_tool_status',{tool:'get_status'});
        assessment(independent,'get_status');
        assert.equal(independent.evidence,null);
      } finally {await second.close();}

      // Ausschließlich die Kopie der künstlichen Sitzung im Testordner entfernen.
      fs.unlinkSync(session);
      const historical = await server.call('get_tool_status',{tool:'get_status'});
      assessment(historical,'get_status','paired');
      observed(historical,first);
      await wait(5100);
      const failure = await server.call('get_status');
      safe(failure);
      assert.equal(failure.valid,false);
      assert.equal(failure.error,'bridge-offline');
      assert.equal(failure.paired,false);
      const latest = await server.call('get_tool_status',{tool:'get_status'});
      assessment(latest,'get_status','failed','present','bridge-offline');
      observed(latest,failure);
      assert.equal((await server.call('get_status')).error,'cancelled');
      observed(await server.call('get_tool_status',{tool:'get_status'}),failure);
      assert.equal((await server.call('get_capabilities')).connection,'untested');
      assert.equal(sim.calls,0); // Kein triggerEvent, auch kein Ping.
    } finally {await server.close();}
  });
});

test('K03 · echtes stdio mit veränderter Referenz oder fehlender künstlicher Sitzung', async () => {
  for (const type of ['manifest','session']) {
    await fixture('ok',async ({sim,env,mod,session})=>{
      if (type==='manifest') fs.appendFileSync(path.join(mod,'entry.tp'),'PRIVATE_MARKER');
      else fs.unlinkSync(session);
      const server = await connect(env);
      try {
        assert.equal((await server.call('get_capabilities')).valid,true);
        const before = await server.call('get_tool_status',{tool:'get_status'});
        assessment(before,'get_status');
        assert.equal(before.evidence,null);
        const failure = await server.call('get_status');
        assert.equal(failure.error,'bridge-offline');
        const read = await server.call('get_tool_status',{tool:'get_status'});
        assessment(read,'get_status','failed','present','bridge-offline');
        observed(read,failure);
        assert.equal(sim.calls,0);
      } finally {await server.close();}
    });
  }
});
