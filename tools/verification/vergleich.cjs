'use strict';
const assert = require('node:assert/strict');
const {connect,cli} = require('../../tests/client.cjs');

function stable(value) {
  const {receivedAt,...rest} = value;
  assert.ok(Number.isFinite(Date.parse(receivedAt)));
  if (rest.report) {
    const {reportId,createdAt,durationMs,...report} = rest.report;
    assert.ok(reportId && Date.parse(createdAt) && durationMs>=0);
    rest.report = report;
  }
  return rest;
}

async function compare() {
  const data = {transport:'stdio',cliMatches:true,states:{},cases:{},errors:{}};
  const server = await connect();
  try {
    const list = await server.client.listTools();
    data.tools = list.tools.map(t=>t.name);
    assert.equal(data.tools.length,7);
    async function both(name,args) {
      const result = await server.call(name,args);
      if (result.report) {
        const {reportId} = result.report;
        const copy = await server.call('get_test_report',{reportId});
        assert.deepEqual(copy.report,result.report);
      }
      const mcp = stable(result);
      assert.deepEqual(mcp,stable(cli(name,args)));
      return mcp;
    }
    data.capabilities = await both('get_capabilities',{});
    data.connection = await both('get_status',{});
    data.status = await both('run_connection_test',{});
    const {profiles,tests} = await both('list_profiles',{});
    for (const {profile} of profiles) data.states[profile] = (await both('get_states',{profile})).state;
    for (const testId of tests) {
      const {report} = await both('run_test',{testId});
      const {outcome,firstDeviation,checks,delayMs,direct,touchPortal,stale,discarded,acknowledgements} = report;
      data.cases[testId] = {outcome,firstDeviation,checks,delayMs,direct,touchPortal,stale,discarded,acknowledgements};
      if (report.comparison) {
        data.cases[testId].comparison = report.comparison;
        data.cases[testId].independent = report.independent;
      }
    }
    for (const profile of ['discord.target','discord.return']) {
      const result = await both('get_states',{profile});
      assert.equal(result.error,'permission-denied');
      data.errors[profile] = result.error;
    }
  } finally { await server.close(); }
  for (const mode of ['missing','old','invalid','offline']) {
    const probe = await connect(mode);
    try {
      const args = {profile:'discord.status'};
      const response = stable(await probe.call('get_states',args));
      assert.deepEqual(response,stable(cli('get_states',args,mode)));
      assert.ok(response.error);
      data.errors[mode] = response.error;
    } finally { await probe.close(); }
  }
  const serialized = JSON.stringify(data);
  assert.doesNotMatch(serialized,/PRIVATE_MARKER|987654321|iVBOR|secret|reportId|session\.json|[0-9a-f]{48}/);
  console.log(serialized);
}
compare().catch(()=>{
  console.error('Vergleich abgebrochen. Einzeltests mit npm test prüfen.');
  process.exitCode = 1;
});
