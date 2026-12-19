'use strict';
const {createService,tools} = require('../../simulation/service.cjs');
const {createInterface} = require('node:readline');
async function main() {
  const [mode,tool,json='{}',fault,...rest] = process.argv.slice(2);
  if (rest.length || !tool || (tool==='--session' && process.argv.length!==4)) throw Error('usage');
  const service = await createService(mode,fault);
  const {inspect} = require('../../packages/protocol/capabilities.cjs').catalog('simulation','simulation',tools);
  const call = (name,args) => name==='get_capabilities' ? inspect(args) : service.call(name,args);
  try {
    if (tool === '--session') {
      for await (const line of createInterface({input:process.stdin})) {
        const request = JSON.parse(line);
        if (Object.keys(request).some(k=>!['name','arguments'].includes(k))) throw Error('request');
        console.log(JSON.stringify(await call(request.name,request.arguments ?? {})));
      }
      return;
    }
    const result = await call(tool,JSON.parse(json));
    console.log(JSON.stringify(result));
    if (result.error) process.exitCode = 1;
  } finally { service.close(); }
}
main().catch(() => {
  console.error('Start mit --simulation, Werkzeug und JSON-Argumenten prüfen.');
  process.exitCode = 2;
});
