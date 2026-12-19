'use strict';
const {Server} = require('@modelcontextprotocol/server');
const {serveStdio,StdioServerTransport} = require('@modelcontextprotocol/server/stdio');
function serve(identity, {createService,tools,source,policy,inspect}) {
  let pending, closing;
  const close = () => closing ??= pending?.then(service=>service.close(),()=>{});
  const transport = new StdioServerTransport(process.stdin,process.stdout,{maxBufferSize:65536});
  const handle = serveStdio(() => {
    const server = new Server(identity,{capabilities:{tools:{}}});
    server.setRequestHandler('tools/list', () => ({tools}));
    server.setRequestHandler('tools/call', async ({params}, ctx) => {
      const result = await dispatch();
      function dispatch() {
        if (inspect && params.name==='get_capabilities') return inspect(params.arguments ?? {});
        pending ??= Promise.resolve().then(createService);
        return pending.then(
          service=>service.call(params.name,params.arguments ?? {},ctx.mcpReq.signal),
          ()=>({source,receivedAt:new Date().toISOString(),valid:false,error:'bridge-offline'})
        );
      }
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

function serveLab(identity, {tools,call}) {
  if (process.argv.length!==3 || process.argv[2]!=='--simulation') process.exit(2);
  serve(identity,{source:'simulation',tools,createService:()=>({call,close(){}})});
}
module.exports = {serve,serveLab};
