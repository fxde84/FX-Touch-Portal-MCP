'use strict';
// Nur als Messhilfe im Kindprozess des Offline-Dauerlaufs laden.
const path = require('node:path');
if (path.resolve(process.argv[1])!==path.resolve(__dirname,'../../mcp.cjs') ||
    process.argv[2]!=='--simulation') throw Error('simulation required');
function measure(event) {
  const handles = process.getActiveResourcesInfo();
  const sockets = handles.filter(x=>/^TCP/.test(x)).length;
  const timers = handles.filter(x=>x==='Timeout').length;
  const {rss,heapUsed} = process.memoryUsage();
  process.stderr.write(JSON.stringify({event,sockets,timers,rss,heapUsed})+'\n');
}
measure('start');
setInterval(()=>measure('sample'),5000).unref();
process.once('exit',()=>measure('exit'));
