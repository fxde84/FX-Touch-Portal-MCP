'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const net = require('node:net');
const {once} = require('node:events');
const {setTimeout:wait} = require('node:timers/promises');
const {createInterface} = require('node:readline');
const {bridge,query,session,ids} = require('../apps/touch-portal-plugin/fxtest/core.cjs');
const {simulate} = require('../simulation/simulation.cjs');
const {createService} = require('../simulation/service.cjs');
const {createService:createLive,createHostService} = require('../modules/connection/service.cjs');
const {fixture} = require('../experiments/background/mcp-test.cjs');

test('r002 · Versandstatus am lokalen Socket und nach der Dateiprüfung',async()=>{
  const saved={APPDATA:process.env.APPDATA,LOCALAPPDATA:process.env.LOCALAPPDATA};
  try{
    for(const create of [createLive,createHostService]){
      for(const fault of ['refused','lost','changed','ok']){
        await fixture('ok',async({env,session,events})=>{
          Object.assign(process.env,env);
          let writes=0;
          const server=net.createServer(socket=>{
            socket.on('error',()=>{});
            createInterface({input:socket}).once('line',line=>{
              if(JSON.parse(line).name==='health'){
                socket.end('{"paired":true}\n');
                return;
              }
              writes++;
              if(fault==='lost')return socket.destroy();
              if(fault==='changed')fs.appendFileSync(events,'changed');
              socket.end('{"name":"ping","reply":true,"values":{}}\n');
            });
          });
          server.listen(0,'127.0.0.1');
          await once(server,'listening');
          const {port}=server.address();
          const api=await create();
          try{
            fs.writeFileSync(session,JSON.stringify({port,secret:'0'.repeat(48)}));
            if(fault==='refused')await new Promise(resolve=>server.close(resolve));
            const result=await api.call('run_connection_test',{});
            assert.equal(result.dispatch,fault==='refused'?'not-sent':fault==='ok'?'confirmed':'unknown');
            assert.equal(result.valid,fault==='ok');
            if(fault!=='ok')assert.equal((await api.call('run_connection_test',{})).error,'cancelled');
            assert.equal(writes,fault==='refused'?0:1);
          }finally{
            api.close();
            if(server.listening)server.close();
          }
        });
      }
    }
  }finally{
    for(const [name,value] of Object.entries(saved)){
      if(value===undefined)delete process.env[name];
      else process.env[name]=value;
    }
  }
});

test('B03/MCP05 · Sitzungswechsel, direkte Schreibversuche und manipulierte Testdatei',async t=>{
  const first = await simulate();
  const old = JSON.parse(fs.readFileSync(session(first.dir)));
  first.close();
  assert.ok(!fs.existsSync(first.dir));
  const next = await simulate();
  t.after(next.close);
  const target = session(next.dir);
  const current = fs.readFileSync(target);
  const {port} = JSON.parse(current);
  const bad = net.connect(port,'127.0.0.1');
  bad.end(JSON.stringify({secret:old.secret,name:'ping'})+'\n');
  await once(bad,'close');
  for (const name of ['discord.target','discord.return']) {
    assert.equal((await query(next.dir,name,true)).error,'permission-denied');
  }
  try {
    fs.writeFileSync(target,JSON.stringify(old));
    await assert.rejects(next.read('ping'),/session/);
  } finally { fs.writeFileSync(target,current); }
  assert.equal(next.calls,0);
  assert.ok((await next.read('ping')).reply);
});

test('MCP07 · zwei lokale Clients, Abbruch und Freigabe vor Ablauf des Zeitlimits',async t=>{
  const sim = await simulate('missing');
  t.after(sim.close);
  const cancel = new AbortController();
  const first = sim.read('ping',cancel.signal);
  for (let i=0; i<50 && !sim.calls; i++) await wait(2);
  assert.equal((await query(sim.dir,'discord.status')).error,'busy');
  cancel.abort();
  await assert.rejects(first,/cancelled/);
  await wait(30);
  const second = await query(sim.dir,'discord.status');
  assert.equal(second.error,'timeout');
  assert.equal(sim.calls,2);
  const service = await createService('--simulation','missing');
  t.after(service.close);
  const request = service.call('get_states',{profile:'discord.status'});
  await wait(20);
  service.close();
  assert.equal((await request).error,'cancelled');
});

test('B04 · Fragmentierung, mehrere Antworten, doppelte Felder, alte Tickets und Übergröße',
  {timeout:8000}, async t=>{
    fs.mkdirSync('.build',{recursive:true});
    const dir = fs.mkdtempSync(path.resolve('.build','transport-'));
    const server = net.createServer();
    server.listen(0,'127.0.0.1');
    await once(server,'listening');
    const stop = bridge(dir,server.address().port,3000);
    t.after(()=>{
      stop();
      server.close();
      fs.rmdirSync(dir);
    });
    const [tp] = await once(server,'connection');
    tp.on('error',()=>{});
    const lines = createInterface({input:tp})[Symbol.asyncIterator]();
    await lines.next();
    tp.write('{"type":"in');
    await wait(5);
    tp.write('fo"}\n');
    for (let i=0; i<100 && !fs.existsSync(session(dir)); i++) await wait(10);
    const ref = ids('ping');
    async function reply() {
      const msg = JSON.parse((await lines.next()).value);
      return {type:'action',actionId:ref.action,data:[{id:ref.field('ticket'),value:msg.states[ref.ticket]}]};
    }
    const run = ()=>query(dir,'ping');
    const line = packet=>JSON.stringify(packet)+'\n';
    const a = run(), old = await reply();
    tp.write(line(old)+line(old));
    assert.ok((await a).reply);
    const b = run(), fresh = await reply();
    tp.write(line({...old,data:[...old.data,...old.data]})+line(fresh));
    assert.ok((await b).reply);
    const c = run(), duplicate = await reply();
    tp.write(line({...duplicate,data:[...duplicate.data,...duplicate.data]}));
    assert.equal((await c).error,'invalid-state');
    const d = run(), extra = await reply();
    tp.write(line({...extra,data:[...extra.data,{id:'unknown',value:'PRIVATE_MARKER'}]}));
    assert.deepEqual(await d,{error:'invalid-state'});
    const e = run();
    await reply();
    tp.write('x'.repeat(8388609));
    assert.equal((await e).error,'disconnected');
    assert.ok(!fs.existsSync(session(dir)));
  });
