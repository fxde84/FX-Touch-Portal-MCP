'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {connect,cli} = require('./client.cjs');

test('MCP03 · Karten mit einer Belegung, fünf leeren Plätzen und ohne Rohwerte', async t => {
  const {call,close} = await connect();
  t.after(close);
  const args = {profile:'discord.cards'};
  const result = await call('get_states',args);
  assert.deepEqual(result.state,cli('get_states',args).state);
  assert.equal(result.state.count,1);
  assert.equal(result.state.slots.length,6);
  assert.ok(result.state.slots.every((s,i)=>s.ok && s.occupied === (i===0)));
  assert.equal(result.state.slots[0].image,'png');
  assert.equal(result.state.slots[0].hasName,true);
  assert.doesNotMatch(JSON.stringify(result),/PRIVATE_MARKER|987654321|iVBOR/);
});

for (const fault of ['ok','missing','old','invalid','offline']) {
  test('stdio und CLI · discord.status · '+fault, async t => {
    const {client,call,close} = await connect(fault);
    t.after(close);
    assert.equal(client.getProtocolEra(),'legacy');
    const {tools} = await client.listTools();
    assert.ok(tools.some(tool => tool.name === 'get_states'));
    const args = {profile:'discord.status'};
    const mcp = await call('get_states',args);
    const local = cli('get_states',args,fault);
    delete mcp.receivedAt;
    delete local.receivedAt;
    assert.deepEqual(mcp,local);
    if (fault === 'ok') {
      assert.deepEqual(mcp.state,{name:args.profile,reply:true,values:{mic:'On',deaf:'Off',voice:'Yes'}});
    } else {
      assert.equal(mcp.error,({missing:'timeout',old:'stale-ticket',invalid:'invalid-state',offline:'bridge-offline'})[fault]);
    }
  });
}
