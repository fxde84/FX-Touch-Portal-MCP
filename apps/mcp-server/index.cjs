'use strict';
const {name,version} = require('../../package.json');
const {serve} = require('../../packages/protocol/stdio.cjs');

function select(args) {
  const [mode,fault='ok',...other] = args;
  if (args.length===1 && mode==='--fachmodule-simulation') {
    return require('../../modules/fachmodule/service.cjs').createMode();
  }
  if (args.length===1 && mode==='--verbindungsstatus-live') {
    return require('../../modules/connection/read-status.cjs').createMode();
  }
  if (args.length===1 && mode==='--jobs-simulation') {
    return require('../../modules/jobs/simulation.cjs');
  }
  if (args.length===1 && mode==='--ausrichtung-live') {
    return require('../../modules/orientation/src/live.cjs');
  }
  if (args.length===1 && mode==='--ausrichtung-simulation') {
    return require('../../modules/orientation/src/simulation.cjs');
  }
  if (args.length===1 && (mode==='--live-rundlauf' || mode==='--host-rundlauf')) {
    const live=require('../../modules/connection/service.cjs');
    if (mode==='--live-rundlauf') return live;
    // Host startet stdio bereits zur Werkzeugerkennung. Die Prüfung beginnt erst beim Aufruf.
    return {source:live.source,tools:live.hostTools,createService:live.createHostService};
  }
  if (mode!=='--simulation' || other.length || !require('../../simulation/simulation.cjs').faults.includes(fault))
    throw Error('mode');
  const sim=require('../../simulation/service.cjs');
  return {source:'simulation',tools:sim.tools,createService:()=>sim.createService(mode,fault)};
}

function start(args) {
  const service = select(args);
  if (service.inspect) return serve({name,version},service);
  const {catalog} = require('../../packages/protocol/capabilities.cjs');
  const inventory = catalog(args[0].slice(2),service.source,service.tools);
  serve({name,version},{...service,...inventory});
}
module.exports = {start,select};
