'use strict';
const {Server}=require('@modelcontextprotocol/server');
const {serveStdio,StdioServerTransport}=require('@modelcontextprotocol/server/stdio');
const {tools,call}=require('./modell.cjs');
if(process.argv.length!==3||process.argv[2]!=='--simulation')process.exit(2);
serveStdio(()=>{
  const server=new Server({name:'fx-seitenlabor',version:'0.1.0'},{capabilities:{tools:{}}});
  server.setRequestHandler('tools/list',()=>({tools}));
  server.setRequestHandler('tools/call',({params})=>{
    const data=call(params.name,params.arguments??{});
    return server.projectCallToolResult({content:[{type:'text',text:JSON.stringify(data)}],structuredContent:data,isError:Boolean(data.error)});
  });
  return server;
},{transport:new StdioServerTransport(process.stdin,process.stdout,{maxBufferSize:65536})});
