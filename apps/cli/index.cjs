'use strict';
const {createService} = require('../../offline/service.cjs');
const {createInterface} = require('node:readline');
async function main() {
  const [mode,tool,json='{}',fault,...rest] = process.argv.slice(2);
  if (rest.length || !tool || (tool==='--session' && process.argv.length!==4)) throw Error('usage');
  const service = await createService(mode,fault);
  try {
    if (tool === '--session') {
      for await (const line of createInterface({input:process.stdin})) {
        const request = JSON.parse(line);
        if (Object.keys(request).some(k=>!['name','arguments'].includes(k))) throw Error('request');
        console.log(JSON.stringify(await service.call(request.name,request.arguments ?? {})));
      }
      return;
    }
    const result = await service.call(tool,JSON.parse(json));
    console.log(JSON.stringify(result));
    if (result.error) process.exitCode = 1;
  } finally { service.close(); }
}
main().catch(() => {
  console.error('Start mit --simulation, Werkzeug und JSON-Argumenten prüfen.');
  process.exitCode = 2;
});
