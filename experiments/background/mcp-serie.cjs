'use strict';
// MCP-L01 · der Client kennt nur stdio, keine Sitzungsdatei oder direkte Brückenabfrage.
const {Client}=require('@modelcontextprotocol/client');
const {StdioClientTransport}=require('@modelcontextprotocol/client/stdio');
const {setTimeout:wait}=require('node:timers/promises');
const {isDeepStrictEqual:same}=require('node:util');
const path=require('node:path');
const {version}=require('../../package.json');

function connection(env) {
  const transport=new StdioClientTransport({command:process.execPath,
    args:[path.join(__dirname,'../../mcp.cjs'),'--live-rundlauf'],env,
    maxBufferSize:65536,stderr:'pipe'});
  const client=new Client({name:'fx-mcp-rundlauf',version});
  let errors=0;
  client.onerror=()=>errors++;
  transport.stderr.on('data',()=>errors++);
  async function init() {
    await client.connect(transport,{timeout:5000});
    const server=client.getServerVersion();
    if (!transport.pid || client.getProtocolEra()!=='legacy' ||
        server?.name!=='fx-touch-portal-mcp' || server.version!==version) throw Error();
    const list=await client.listTools({},{timeout:5000});
    const names=list.tools.map(t=>t.name);
    if (list.nextCursor || !same(names,['get_status','run_connection_test','get_capabilities']) ||
        !list.tools.every(t=>t.inputSchema.additionalProperties===false &&
          same(Object.keys(t.inputSchema.properties),[]) &&
          t.annotations.readOnlyHint===(t.name!=='run_connection_test'))) throw Error();
    return {server:server.name,version:server.version,transport:'stdio',
      handshake:'initialize',tools:names};
  }
  async function call(name,args,options={timeout:7500}) {
    const result=await client.callTool({name,arguments:args},options);
    const data=result.structuredContent;
    if (!data || !same(result.content,[{type:'text',text:JSON.stringify(data)}]) ||
        Boolean(result.isError)!==Boolean(data.error)) throw Error();
    return data;
  }
  async function close() {
    await client.close();
    return {closed:transport.pid===null,errors};
  }
  return {init,call,close};
}

async function series(env) {
  const probe=connection(env);
  const started=performance.now();
  const report={startedAt:new Date().toISOString(),protocol:null,toolCalls:0,
    paired:0,roundtrips:0,repliesMs:[],completed:false,reason:null};
  let stage='initialize';
  try {
    report.protocol=await probe.init();
    for (let i=1;i<=5;i++) {
      if (i>1) await wait(5000);
      stage='run_connection_test';
      report.toolCalls++;
      const status=await probe.call('run_connection_test',{});
      const {receivedAt,...rest}=status;
      if (status.error) {
        const accepted=['busy','timeout','stale-ticket','invalid-state','bridge-offline','cancelled','rate-limit','limit'];
        stage=accepted.includes(status.error)?status.error:'tool-error';
        throw Error();
      }
      stage='unexpected-response';
      if (!Number.isFinite(Date.parse(receivedAt)) || !same(rest,{
        source:'r002',mode:'live-rundlauf',revision:'mcp-live-r001',version,
        component:'de.fxde84.fxtest',manifest:2,api:10,sequence:i,paired:true,
        dispatch:'confirmed',roundtrip:'passed',target:'untested',tablet:'untested',valid:true
      })) throw Error();
      report.paired++;
      report.roundtrips++;
      report.repliesMs.push(Math.round(performance.now()-started));
    }
  } catch {
    report.reason=stage;
  } finally {
    try {
      report.cleanup=await probe.close();
      if (!report.cleanup.closed || report.cleanup.errors) report.reason??='transport';
    } catch { report.reason??='close'; }
  }
  report.completed=report.reason===null && report.roundtrips===5;
  return report;
}

module.exports={connection,series};
if (require.main===module) (async()=>{
  if (process.argv.length!==3 || process.argv[2]!=='--live-rundlauf') throw Error();
  const result=await series();
  console.log(JSON.stringify(result));
  if (!result.completed) process.exitCode=1;
})().catch(()=>{console.error('MCP-Messung nicht verfügbar.');process.exitCode=2;});
