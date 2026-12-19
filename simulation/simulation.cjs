'use strict';
const fs = require('node:fs');
const path = require('node:path');
const net = require('node:net');
const {once} = require('node:events');
const {createInterface} = require('node:readline');
const {setTimeout: wait} = require('node:timers/promises');
const {bridge, query, session, ids, id} = require('../apps/touch-portal-plugin/fxtest/core.cjs');
const {fixtures,catalog} = require('./registry.cjs');

const faults = ['ok', 'missing', 'old', 'invalid', 'offline'];
async function simulate(fault = 'ok') {
  if (!faults.includes(fault)) throw Error('mode');
  const root = path.resolve(__dirname, '../.build');
  fs.mkdirSync(root, {recursive:true});
  const dir = fs.mkdtempSync(path.join(root, 'isolated-'));
  const server = net.createServer();
  let stop, tp, expected, closed = false, calls = 0, sample;
  function close() {
    if (closed) return;
    closed = true;
    stop?.();
    tp?.destroy();
    server.close();
    fs.rmdirSync(dir);
  }
  async function read(name, signal, data) {
    if (closed || !expected || (name !== 'health' && !Object.hasOwn(fixtures, name))) throw Error('offline');
    sample = data;
    return query(dir, name, false, signal, expected);
  }
  const api = {read, close, dir, get calls() { return calls; }};
  if (fault === 'offline') return api;
  try {
    server.maxConnections = 1;
    server.listen(0, '127.0.0.1');
    await once(server, 'listening');
    stop = bridge(dir, server.address().port, 350, {catalog,diagnostics:true,readOnly:true});
    [tp] = await once(server, 'connection',{signal:AbortSignal.timeout(2000)});
    server.close();
    tp.on('error', () => {});
    const lines = createInterface({input:tp});
    const post = data => tp.write(JSON.stringify(data) + '\n');
    const events = new Map(Object.keys(fixtures).map(name => [ids(name).event,name]));
    let paired = false;
    lines.on('line', line => {
      const msg = JSON.parse(line);
      if (!paired && msg.type === 'pair' && msg.id === id) {
        paired = true;
        return post({type:'info', sdkVersion:13});
      }
      calls++;
      const name = events.get(msg.eventId);
      if (!paired || msg.type !== 'triggerEvent' || !name) return tp.destroy();
      const ref = ids(name);
      const ticket = msg.states[ref.ticket];
      if (!/^[a-f0-9]{48}$/.test(ticket) || fault === 'missing') return;
      const fields = fixtures[name](sample);
      const data = [{id:ref.field('ticket'), value:fault === 'old' ? '0'.repeat(48) : ticket}];
      for (const key of Object.keys(catalog.profiles[name].fields)) {
        data.push({id:ref.field(key), value:fields[key]});
      }
      if (fault === 'invalid' && data.length > 1) data[1].value = 'PRIVATE_MARKER';
      post({type:'action', actionId:ref.action, data});
    });
    for (let i=0; i<150 && !fs.existsSync(session(dir)); i++) await wait(10);
    if (!fs.existsSync(session(dir))) throw Error('offline');
    expected = JSON.parse(fs.readFileSync(session(dir)));
    return api;
  } catch (error) {
    close();
    throw error;
  }
}
module.exports = {simulate,faults};
