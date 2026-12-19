'use strict';
// Modell für genau eine Halteprobe. Keine Verbindung zu Gerät oder Brücke.
const pluginId = 'demo.fx.local';
const actionId = pluginId+'.hold';
const windowMs = 2000, capacity = 16;
const message = (type,atMs,fields={})=>({atMs,packet:{pluginId,actionId,type,data:[],...fields}});
const down = message('down',0), up = message('up',700);
const reference = require('../../references/r002-entry.json').categories[0].actions;
const ping = reference.find(a=>a.id==='de.fxde84.fxtest.ping.reply');
const plans = {
  H01:{events:[down,up]},
  H02:{events:[message('action',0)]},
  H03:{events:[down]},
  H04:{events:[up]},
  H05:{events:[down,message('down',100),up]},
  H06:{events:[down,up,message('up',710)]},
  H07:{events:[down,message('up',700,{actionId:'demo.other'})]},
  H08:{events:[down,{atMs:300,stop:'disconnect'},up]},
  H09:{events:[down,{atMs:300,stop:'new-session'},up]},
  H10:{events:[message('down',0,{pluginId:'demo.other'}),up]},
  H11:{events:[down,message('up',700,{data:[{id:'demo',value:'PRIVATE_MARKER'}]})]},
  H12:{events:[message('down',800),up]},
  H13:{events:[down,message('up',2000)]},
  H14:{events:[down,message('up',2001)]},
  H15:{events:[down,up],devices:2},
  H16:{events:[down,{atMs:500,stop:'cancelled'},up]},
  H17:{events:[down,up,message('down',800),message('up',1100)]},
  H18:{events:Array.from({length:capacity+1},(_,i)=>message('down',i))},
  H19:{events:[down,up],supported:Boolean(ping.lines.onhold?.length)},
  H20:{events:[down,message('up',0)]},
  H21:{events:[]},
  H22:{events:[down,message('action',200),up]},
  H23:{events:[message('down',-1),up]},
  H24:{events:[down,up],devices:0}
};

function assess({events,devices=1,supported=true}) {
  let downMs=null,upMs=null,processed=0,previous=-1;
  function result(firstDeviation) {
    const confirmed=firstDeviation===null;
    return {downMs,upMs,processed,firstDeviation,confirmed,
      durationMs:confirmed?upMs-downMs:null};
  }
  if (!supported) return result('unsupported');
  if (devices!==1) return result(devices===0?'no-device':'ambiguous-device');
  if (events.length>capacity) return result('overflow');
  for (const {atMs,packet,stop} of events) {
    processed++;
    if (!Number.isSafeInteger(atMs) || atMs<previous || atMs<0) return result('invalid-time');
    if (atMs>windowMs) return result('deadline');
    previous=atMs;
    if (stop) return result(stop);
    if (packet.pluginId!==pluginId) return result('foreign-plugin');
    if (packet.actionId!==actionId) return result('foreign-action');
    if (!Array.isArray(packet.data) || packet.data.length) return result('invalid-data');
    if (packet.type==='down') {
      if (downMs!==null) return result(upMs===null?'duplicate-down':'second-cycle');
      downMs=atMs;
    } else if (packet.type==='up') {
      if (downMs===null) return result('up-without-down');
      if (upMs!==null) return result('duplicate-up');
      upMs=atMs;
    } else return result('unexpected-type');
  }
  return result(downMs===null?'missing-down':upMs===null?'missing-up':null);
}
function simulateHold(id) {
  const plan=plans[id];
  return {id,source:'simulation',definition:id==='H19'?'r002.ping':'demo.hold',
    windowMs,capacity,devices:plan.devices??1,events:plan.events.length,...assess(plan),
    retries:0,realTouch:'untested'};
}
module.exports={holdIds:Object.keys(plans),simulateHold};
