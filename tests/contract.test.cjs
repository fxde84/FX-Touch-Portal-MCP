'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const net = require('node:net');
const {once} = require('node:events');
const {createInterface} = require('node:readline');
const {execFile} = require('node:child_process');
const {promisify} = require('node:util');
const {setTimeout:wait} = require('node:timers/promises');
const {id,ids,bridge,profiles,session} = require('../apps/touch-portal-plugin/fxtest/core.cjs');
const reference = require('../references/r002-entry.json');
const cat = reference.categories[0];

test('r002 · alle Profilverträge und Manifest-IDs', () => {
  const original = require('../references/r002/fxtest/profiles.json');
  assert.deepEqual(profiles,original);
  assert.equal(reference.id,id);
  assert.equal(reference.version,2);
  assert.equal(reference.api,10);
  assert.equal(Object.keys(profiles).length,5);
  for (const [i,name] of Object.keys(profiles).entries()) {
    const ref = ids(name);
    assert.equal(cat.events[i].id,ref.event);
    assert.equal(cat.events[i].localstates[0].id,ref.ticket);
    assert.equal(cat.actions[i].id,ref.action);
    assert.deepEqual(cat.actions[i].data.map(f=>f.id),['ticket',...Object.keys(profiles[name].fields)].map(ref.field));
  }
});

test('r002 · Original-CLI mit fünf Profilen und Sammelprüfung in eigener Sitzung', {timeout:10000}, async t => {
  fs.mkdirSync('.build',{recursive:true});
  const base = fs.mkdtempSync(path.resolve('.build','contract-'));
  const dir = path.join(base,'fx-tp-test');
  const server = net.createServer();
  server.listen(0,'127.0.0.1');
  await once(server,'listening');
  const stop = bridge(dir,server.address().port,1000);
  t.after(() => {
    stop();
    server.close();
    assert.ok(!fs.existsSync(session(dir)));
    fs.rmdirSync(dir);
    fs.rmdirSync(base);
  });
  const [tp] = await once(server,'connection');
  const events = [];
  const tickets = new Set();
  const post = p => tp.write(JSON.stringify(p)+'\n');
  createInterface({input:tp}).on('line',line => {
    const msg = JSON.parse(line);
    if (msg.type === 'pair') return post({type:'info'});
    const index = cat.events.findIndex(e=>e.id===msg.eventId);
    const name = Object.keys(profiles)[index];
    events.push(name);
    const number = msg.states[cat.events[index].localstates[0].id];
    assert.ok(/^[a-f0-9]{48}$/.test(number) && !tickets.has(number));
    tickets.add(number);
    const values = {ticket:number, mic:'On',deaf:'Off',voice:'No',connected:'Connected',list:'<None>'};
    const data = cat.actions[index].data.map(({id}) => {
      const field = id.split('.').at(-1);
      return {id,value:values[field] ?? (field.startsWith('Speaking') ? 'Off' : '')};
    });
    post({type:'action',actionId:cat.actions[index].id,data});
  });
  for (let i=0; i<100 && !fs.existsSync(session(dir)); i++) await wait(10);
  assert.ok(fs.existsSync(session(dir)));
  const run = (...args) => promisify(execFile)(process.execPath,args,{
    env:{...process.env,LOCALAPPDATA:base},windowsHide:true,timeout:3000
  });
  const read = async (...args) => JSON.parse((await run('apps/touch-portal-plugin/test.cjs',...args)).stdout);
  assert.deepEqual(await read('health'),{paired:true});
  for (const name of Object.keys(profiles)) {
    if (profiles[name].change) {
      await assert.rejects(read(name),{code:2});
      assert.deepEqual(await read(name,'--ausloesen'),{name,reply:true,values:{},effect:'unverified'});
    } else if (name === 'discord.cards') {
      const slots = Array.from({length:6},(_,i)=>({slot:i+1,occupied:false,hasName:false,
        image:'empty',speaking:false,matches:true,ok:true}));
      assert.deepEqual(await read(name),{name,reply:true,connected:'Connected',voice:'No',count:0,slots});
    } else {
      const values = name === 'ping' ? {} : {mic:'On',deaf:'Off',voice:'No'};
      assert.deepEqual(await read(name),{name,reply:true,values});
    }
  }
  const summary = await run('apps/touch-portal-plugin/pruefen.cjs');
  assert.match(summary.stdout,/Discord Connected .*Weitere Personen 0 .*Mute On .*Deafen Off/);
  assert.deepEqual(events,[...Object.keys(profiles),'discord.cards','discord.status']);
});
