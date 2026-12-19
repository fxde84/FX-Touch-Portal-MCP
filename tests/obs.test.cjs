'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {connect,cli} = require('./client.cjs');
const {snapshot,fixture,decodeEvent} = require('../integrations/obs/obs.cjs');

test('B13 · OBS-Protokoll 5.x · nur Version, Status und Ausgangsereignis',()=>{
  const requests = [];
  const observed = snapshot(request=>{
    assert.equal(request.op,6);
    requests.push(request.d.requestType);
    return fixture()(request);
  });
  assert.deepEqual(requests,['GetVersion','GetStreamStatus']);
  assert.deepEqual(observed.values,{outputActive:false,outputReconnecting:false});
  assert.equal(snapshot(req=>{
    assert.equal(req.d.requestType,'GetVersion');
    return fixture(false,true)(req);
  }).error,'unsupported');
  for (const change of [d=>d.requestId='old',d=>d.requestStatus.result=false,
    d=>d.responseData.outputActive='false',d=>delete d.responseData.outputReconnecting]) {
    const result = snapshot(req=>{
      const packet = fixture()(req);
      if (req.d.requestType==='GetStreamStatus') change(packet.d);
      return packet;
    });
    assert.equal(result.error,'invalid-state');
  }
  assert.equal(decodeEvent({op:5,d:{eventType:'RecordStateChanged'}}),undefined);
});

test('B13 · synthetische OBS-Daten mit und ohne GetStreamStatus über CLI und MCP',async t=>{
  const {call,close} = await connect();
  t.after(close);
  const args = {profile:'obs.stream.status'};
  const result = await call('get_states',args);
  assert.deepEqual(result.state,cli('get_states',args).state);
  assert.equal(result.via,'direct');
  assert.equal(result.state.values.outputActive,false);
  assert.doesNotMatch(JSON.stringify(result),/PRIVATE_MARKER|Timecode/);
  for (const testId of ['O01','O02']) {
    const mcp = await call('run_test',{testId});
    const local = cli('run_test',{testId});
    assert.deepEqual(mcp.report.checks,local.report.checks);
    assert.deepEqual(mcp.report.observations,local.report.observations);
    assert.equal(mcp.report.outcome,testId==='O01'?'passed':'unknown');
    assert.equal(mcp.error,testId==='O01'?undefined:'unsupported');
    assert.equal(local.error,mcp.error);
    assert.doesNotMatch(JSON.stringify(mcp),/PRIVATE_MARKER/);
  }
});
