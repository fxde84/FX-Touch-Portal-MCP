'use strict';
const assert = require('node:assert/strict');
const {spawnSync} = require('node:child_process');
const {Client} = require('@modelcontextprotocol/client');
const {StdioClientTransport} = require('@modelcontextprotocol/client/stdio');

async function connect(fault='ok',modern=false) {
  const transport = new StdioClientTransport({
    command:process.execPath, args:['mcp.cjs','--simulation',fault], stderr:'pipe'
  });
  const client = new Client({name:'fx-probe',version:'1.0.0'},
    modern ? {versionNegotiation:{mode:'auto'}} : {});
  let errors = 0;
  transport.stderr.on('data', () => errors++);
  client.onerror = () => errors++;
  await client.connect(transport,{timeout:5000});
  async function call(name,args={},options) {
    const result = await client.callTool({name,arguments:args},options);
    const data = result.structuredContent;
    assert.ok(data);
    assert.equal(Boolean(result.isError),Boolean(data.error));
    assert.deepEqual(JSON.parse(result.content[0].text),data);
    return data;
  }
  async function close() {
    await client.close();
    assert.equal(errors,0);
  }
  return {client,call,close};
}
function cli(name,args={},fault='ok') {
  const child = spawnSync(process.execPath,['cli.cjs','--simulation',name,JSON.stringify(args),fault],
    {encoding:'utf8',timeout:5000,windowsHide:true});
  assert.equal(child.stderr,'');
  const result = JSON.parse(child.stdout);
  assert.equal(child.status,result.error ? 1 : 0);
  return result;
}
module.exports = {connect,cli};
