'use strict';

// Nur eine künstliche Touch-Portal-Verbindung und eine temporäre lokale Sitzung.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const net = require('node:net');
const path = require('node:path');
const {once} = require('node:events');
const {createInterface} = require('node:readline');
const {setTimeout: wait} = require('node:timers/promises');
const {Client} = require('@modelcontextprotocol/client');
const {StdioClientTransport} = require('@modelcontextprotocol/client/stdio');
const core = require('../../../apps/touch-portal-plugin/fxtest/core.cjs');
const {createObserver, actionId, instanceId, orientationId, ttlMs} = require('../../../apps/touch-portal-plugin/fxtest/orientation.cjs');
const live = require('../src/live.cjs');

const phone = 'Testinstanz A';
const tablet = 'Testinstanz B';
function rotation(instance, value) {
  return {type:'action', pluginId:core.id, actionId, data:[
    {id:instanceId, value:instance}, {id:orientationId, value}
  ]};
}

async function model() {
  let time = 0;
  const observer = createObserver(() => time);
  assert.equal(observer.assign('', tablet), false);
  assert.equal(observer.assign(phone, phone), false);
  assert.equal(observer.assign(phone, tablet), true);
  const event = rotation(phone,'1');
  for (const invalid of [
    {...event, pluginId:'foreign'}, {...event, actionId:'foreign'}, {...event, extra:true},
    {...event, data:[...event.data, event.data[0]]},
    {...event, data:[event.data[0], event.data[0]]},
    {...event, data:[{...event.data[0], extra:true}, event.data[1]]},
    {...event, data:[event.data[0], {id:'wrong', value:'1'}]},
    rotation('','1'), rotation('foreign','2')
  ]) {
    observer.observe(invalid);
    assert.equal(observer.read('phone').reason, 'missing');
    assert.equal(observer.read('tablet').reason, 'missing');
  }
  observer.observe(event);
  time = 10;
  observer.observe({...event, data:rotation(tablet,'1').data.reverse()});
  time = ttlMs;
  assert.equal(observer.read('phone').screen, 'portrait');
  time++;
  assert.equal(observer.read('phone').reason, 'expired');
  assert.equal(observer.read('tablet').screen, 'portrait');
  for (const invalid of ['3', 1, '01', '', null]) {
    observer.observe(rotation(tablet,invalid));
    assert.equal(observer.read('tablet').reason, 'unknown');
    assert.equal(observer.read('tablet').screen, 'unknown');
  }
  observer.observe(rotation(phone,'2'));
  assert.equal(observer.read('phone').seq, 2);
  assert.equal(observer.assign(tablet,phone), true);
  assert.equal(observer.read('phone').seq, null);
  observer.observe(event);
  assert.equal(observer.read('tablet').seq, 1);
  assert.equal(observer.assign(phone,phone), false);
  assert.equal(observer.read('tablet').reason, 'unassigned');

  const clean = observer.read('tablet');
  for (const bad of [{...clean, extra:phone}, {...clean, device:'phone'}, {...clean, valid:true}]) {
    const service = await live.createService(async () => bad);
    assert.equal((await service.call('get_orientation',{device:'tablet'})).error,'invalid-state');
    service.close();
  }
}

async function transport() {
  const root = path.resolve(__dirname,'../../..');
  fs.mkdirSync(path.join(root,'.build'), {recursive:true});
  const base = fs.mkdtempSync(path.join(root,'.build','orientation-'));
  const dir = path.join(base,'fx-tp-test');
  const server = net.createServer();
  server.listen(0, '127.0.0.1');
  await once(server,'listening');
  const stop = core.bridge(dir, server.address().port, 1000);
  const client = new Client({name:'fx-orientation-offline', version:'1.0.0'});
  try {
    const [tp] = await once(server,'connection');
    tp.on('error', () => {});
    const received = [];
    createInterface({input:tp}).on('line', line => received.push(JSON.parse(line)));
    async function until(check) {
      for (let i=0; i<100; i++) {
        if (await check()) return;
        await wait(10);
      }
      assert.fail('Simulierter Kanal antwortete nicht');
    }
    const post = message => tp.write(JSON.stringify(message)+'\n');
    await until(() => received.length === 1);
    assert.deepEqual(received.shift(), {type:'pair',id:core.id});
    post(rotation(phone,'1'));
    const info = {type:'info', status:'paired', pluginId:core.id, pluginVersion:3};
    post(info);
    await until(() => fs.existsSync(core.session(dir)));
    await client.connect(new StdioClientTransport({
      command:process.execPath, args:[path.join(root,'mcp.cjs'),'--ausrichtung-live'],
      env:{LOCALAPPDATA:base}, stderr:'pipe'
    }), {timeout:5000});
    assert.deepEqual((await client.listTools()).tools.map(t=>t.name), ['get_orientation','get_capabilities']);
    async function call(args, name='get_orientation') {
      const result = await client.callTool({name, arguments:args});
      assert.ok(!JSON.stringify(result).includes('Testinstanz'));
      assert.deepEqual(JSON.parse(result.content[0].text), result.structuredContent);
      return result.structuredContent;
    }
    const read = device => call({device});
    assert.equal((await read('phone')).reason,'unassigned');
    for (const args of [{}, {device:phone}, {device:'phone',page:'x'}]) {
      assert.equal((await call(args)).error,'invalid-input');
    }
    assert.equal((await call({},'simulate_orientation')).error,'permission-denied');
    assert.equal((await call({},'orientation.assign')).error,'permission-denied');
    const session = JSON.parse(fs.readFileSync(core.session(dir)));
    assert.deepEqual(await core.assignOrientation(dir,phone,tablet,session),{assigned:true});
    assert.equal((await read('phone')).reason,'missing');
    post(rotation(phone,'1'));
    await until(async () => (await read('phone')).valid);
    assert.deepEqual(await read('phone'), {source:'touch-portal-event',profile:'device.orientation',
      device:'phone',valid:true,reason:null,screen:'portrait',seq:1});
    assert.equal(received.length,0);

    const ping = core.query(dir,'ping');
    await until(() => received.length > 0);
    const ref = core.ids('ping');
    const trigger = received.shift();
    assert.equal(trigger.eventId,ref.event);
    post(rotation(tablet,'2'));
    post(rotation(phone,'2'));
    await until(async () => (await read('phone')).seq === 2);
    assert.equal((await read('tablet')).screen,'landscape');
    assert.equal((await read('tablet')).seq,1);
    post({type:'action',actionId:ref.action, data:[
      {id:ref.field('ticket'),value:trigger.states[ref.ticket]}
    ]});
    assert.equal((await ping).reply,true);
    assert.equal(received.length,0);
    assert.ok(!fs.readFileSync(core.session(dir),'utf8').includes('Testinstanz'));
    post(info);
    await until(async () => (await read('tablet')).reason === 'unassigned');
    tp.destroy();
    await until(() => !fs.existsSync(core.session(dir)));
    assert.equal((await read('phone')).error,'bridge-offline');
  } finally {
    await client.close();
    stop();
    server.close();
    fs.rmdirSync(dir);
    fs.rmdirSync(base);
  }
}

model().then(transport).then(() => console.log('Drehungen, Zuordnung, Frist, Ticket, stdio und Trennung bestanden'))
  .catch(error => { console.error(error); process.exitCode = 1; });
