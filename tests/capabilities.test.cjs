'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {connect,cli} = require('./client.cjs');
const {select} = require('../apps/mcp-server/index.cjs');
const {catalog} = require('../packages/protocol/capabilities.cjs');
const {version} = require('../package.json');

test('Werkzeugübersicht funktioniert auch bei fehlender Kopplung',async t=>{
  const server = await connect('offline');
  t.after(server.close);
  const info = await server.call('get_capabilities');
  assert.equal(info.version,version);
  assert.equal(info.mode,'simulation');
  assert.equal(info.connection,'untested');
  assert.deepEqual(info.tools,cli('get_capabilities').tools);
  assert.deepEqual(info.tools.map(t=>t.name),(await server.client.listTools()).tools.map(t=>t.name));
  assert.equal((await server.call('get_capabilities',{device:'phone'})).error,'invalid-input');
  assert.equal((await server.call('get_status')).error,'bridge-offline');
});

test('Host und einmaliger Rundlauf trennen Status, aktive Probe und Katalog',async()=>{
  for (const mode of ['--host-rundlauf','--live-rundlauf']) {
    const service = select([mode]);
    const info = catalog(mode.slice(2),service.source,service.tools).inspect({});
    assert.deepEqual(info.tools,[
      {name:'get_status',readOnly:true},
      {name:'run_connection_test',readOnly:false},
      {name:'get_capabilities',readOnly:true}
    ]);
    const calls = [];
    const api = await service.createService(()=>async name=>{
      calls.push(name);
      return {paired:true};
    });
    try {
      assert.equal((await api.call('get_status',{roundtrip:true})).error,'invalid-input');
      assert.equal((await api.call('run_connection_test',{roundtrip:true})).error,'invalid-input');
      assert.deepEqual(calls,[]);
      assert.equal((await api.call('get_status',{})).roundtrip,'untested');
      assert.deepEqual(calls,['health']);
    } finally { api.close(); }
  }
});
