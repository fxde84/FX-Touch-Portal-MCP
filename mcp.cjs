'use strict';
const {Server} = require('@modelcontextprotocol/server');
const {serveStdio,StdioServerTransport} = require('@modelcontextprotocol/server/stdio');
const {version} = require('./package.json');

function select(args) {
  const [mode,fault='ok',...other] = args;
  if (args.length===1 && mode==='--ausrichtung-live') {
    return require('./ausrichtung/live.cjs');
  }
  if (args.length===1 && mode==='--ausrichtung-simulation') {
    return require('./ausrichtung/dienst.cjs');
  }
  if (args.length===1 && (mode==='--live-rundlauf' || mode==='--host-rundlauf')) {
    const live=require('./hintergrund/mcp-dienst.cjs');
    if (mode==='--live-rundlauf') return live;
    // Host startet stdio bereits zur Werkzeugerkennung. Die Prüfung beginnt erst beim Aufruf.
    return {source:live.source,tools:live.hostTools,createService:live.createHostService};
  }
  if (mode!=='--simulation' || other.length || !require('./offline/simulation.cjs').faults.includes(fault))
    throw Error('mode');
  const sim=require('./offline/service.cjs');
  return {source:'simulation',tools:sim.tools,createService:()=>sim.createService(mode,fault)};
}

async function main() {
  const {createService,tools,source,policy}=select(process.argv.slice(2));
  // Ein reiner Protokoll-Probeprozess benötigt weder Port noch Sitzungsdatei.
  let pending;
  const close = () => pending?.then(service=>service.close(),()=>{});
  const transport = new StdioServerTransport(process.stdin,process.stdout,{maxBufferSize:65536});
  const handle = serveStdio(() => {
    const server = new Server({name:'fx-testbruecke',version},{capabilities:{tools:{}}});
    server.setRequestHandler('tools/list', () => ({tools}));
    server.setRequestHandler('tools/call', async ({params}, ctx) => {
      pending ??= createService();
      const result = await pending.then(
        service=>service.call(params.name,params.arguments ?? {},ctx.mcpReq.signal),
        ()=>({source,receivedAt:new Date().toISOString(),valid:false,error:'bridge-offline'})
      );
      return server.projectCallToolResult({
        content:[{type:'text',text:JSON.stringify(result)}],
        structuredContent:result, isError:Boolean(result.error)
      });
    });
    return server;
  }, {transport});
  const onclose = transport.onclose;
  const timer = policy && setTimeout(()=>handle.close().finally(close),policy.lifetimeMs);
  transport.onclose = () => { clearTimeout(timer); onclose?.(); close(); };
  for (const signal of ['SIGINT','SIGTERM']) {
    process.once(signal, () => handle.close().finally(close));
  }
}
main().catch(() => {
  console.error('Ungültiger Start. Für die isolierte Prüfung --simulation verwenden.');
  process.exitCode = 1;
});
