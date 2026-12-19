'use strict';
// H-L02. Getrennte ID, kein eigener Server, nur pair an Touch Portal.
const net = require('node:net');
const fs = require('node:fs');
const path = require('node:path');
const {isDeepStrictEqual} = require('node:util');
const {parseProfiles: uniqueJSON} = require('../../apps/touch-portal-plugin/fxtest/catalog.cjs');
const id = 'de.fxde84.fxhold', action = id+'.standard';
const limits = Object.freeze({pairMs:5000, waitMs:90000, holdMs:10000, quietMs:500,
  packets:16, bytes:16384});
const extended=Object.freeze({...limits,waitMs:300000});
const ms = ()=>Math.floor(performance.now());

function receive(socket, {signal, ready=()=>{}, clock=ms, policy=limits, pageOnly=false}={}) {
  return new Promise(resolve=>{
    let timer, pending='', paired=false, done=false, packets=0, down=null, up=null;
    let mainPage='unknown';
    let since=clock(), deadline=since+policy.pairMs, expired='no-pair';
    const abort=()=>finish('cancelled');
    function finish(reason) {
      if (done) return;
      done=true;
      clearTimeout(timer);
      signal?.removeEventListener('abort',abort);
      socket.destroy();
      const confirmed=reason===null && down!==null && up!==null;
      resolve({paired,mainPage,confirmed,reason,downMs:down,upMs:up,
        durationMs:confirmed?up-down:null,packets});
    }
    function arm(at,delay,reason) {
      clearTimeout(timer);
      deadline=at+delay;
      expired=reason;
      function check() {
        const remaining=deadline-clock();
        if (remaining>0) timer=setTimeout(check,remaining);
        else finish(pending?'partial-frame':expired);
      }
      timer=setTimeout(check,delay);
    }
    function packet(p) {
      if (!p || typeof p.type!=='string') return finish('invalid-packet');
      if (++packets>policy.packets) return finish('overflow');
      const now=clock();
      if (now<since) return finish('invalid-time');
      if (now>deadline) return finish(expired);
      if (p.type==='closePlugin') return finish('closed');
      if (p.type==='info') {
        if (paired) return finish('new-session');
        if ((p.status!==undefined && p.status!=='paired') ||
            (p.pluginId!==undefined && p.pluginId!==id) ||
            (p.pluginVersion!==undefined && String(p.pluginVersion)!=='2')) return finish('pair-refused');
        const secondary=p.currentPagePathSecondaryDevices;
        if (secondary!==undefined && (!Array.isArray(secondary) || secondary.length))
          return finish('ambiguous-device');
        const current=p.currentPagePathMainDevice;
        if (current!=null && current!=='') {
          if (typeof current!=='string') return finish('invalid-page');
          const file=title+'.tml';
          mainPage=[file,'/'+file,'\\'+file].includes(current)?'lab':'other';
          if (mainPage==='other') return finish('different-page');
        }
        since=now;
        paired=true;
        if (pageOnly) return finish('page-check');
        arm(now,policy.waitMs,'missing-down');
        ready(mainPage);
        return;
      }
      if (!paired) return finish('no-pair');
      if (p.type==='broadcast') return finish('context-change');
      if (p.type==='settings') return;
      if (p.type!=='down' && p.type!=='up') return finish('unexpected-type');
      if (p.pluginId!==id) return finish('foreign-plugin');
      if (p.actionId!==action) return finish('foreign-action');
      if (!Array.isArray(p.data) || p.data.length) return finish('invalid-data');
      const elapsed=now-since;
      if (p.type==='down') {
        if (down!==null) return finish(up===null?'duplicate-down':'second-cycle');
        down=elapsed;
        arm(now,policy.holdMs,'missing-up');
      } else {
        if (down===null) return finish('up-without-down');
        if (up!==null) return finish('duplicate-up');
        if (elapsed<down) return finish('invalid-time');
        up=elapsed;
        arm(now,policy.quietMs,null);
      }
    }
    socket.once('error',()=>finish('connection-error'));
    socket.once('close',()=>finish('disconnected'));
    socket.once('end',()=>finish('disconnected'));
    if (signal?.aborted) return abort();
    signal?.addEventListener('abort',abort,{once:true});
    socket.setEncoding('utf8');
    socket.on('data',chunk=>{
      pending+=chunk;
      while (!done) {
        const stop=pending.indexOf('\n');
        if (stop<0) {
          if (Buffer.byteLength(pending)>policy.bytes) finish('oversize');
          return;
        }
        const line=pending.slice(0,stop);
        pending=pending.slice(stop+1);
        if (Buffer.byteLength(line)>policy.bytes) return finish('oversize');
        try { packet(uniqueJSON(line)); } catch { return finish('invalid-packet'); }
      }
    });
    arm(since,policy.pairMs,'no-pair');
    socket.once('connect',()=>socket.write(JSON.stringify({type:'pair',id})+'\n'));
  });
}

// Beobachtete Zuordnung der importierten Laborseite in Touch Portal 4.7.
const title='FX Halteprobe r001';
function bound(page) {
  const grid=page?.BUTTONS;
  if (page?.KEY_TITLE!==title || page.KEY_ROWS!==1 || page.KEY_COLUMNS!==3 ||
      !Array.isArray(grid) || !Array.isArray(grid[0]) ||
      grid.flat().filter(b=>b && Object.keys(b).length).length!==2) return false;
  const [left,,right]=grid[0], ha=right?.HA, visual=right?.HCV;
  const empty=a=>Array.isArray(a) && a.length===0;
  const pulse=left?.A;
  return left?.id==='fxlab01h01pulse' && left.T==='Tippen' && !left.HA &&
    Array.isArray(pulse) && pulse.length===3 &&
    pulse[0]?.KEY_TYPE==='CHANGE_BUTTON_VISUALS_ACTION' &&
    pulse[1]?.KEY_TYPE==='TIMER_ACTION' && pulse[1].KEY_TIMER_VALUE==='350' &&
    pulse[2]?.KEY_TYPE==='CHANGE_BUTTON_VISUALS_ACTION' &&
    right?.id==='fxlab01h01hold' && right.T==='Halten' && empty(right.A) &&
    [left,right].every(b=>empty(b.E) && empty(b.C) && empty(b.kIAs)) &&
    visual?.KEY_TYPE==='CHANGE_BUTTON_VISUALS_ACTION' && visual.KEY_TITLE==='Gehalten' &&
    visual.kIEn===true && visual.KEY_IS_CHANGE_TITLE===true &&
    ha?.KEY_TYPE==='PLUGIN_ACTION' && ha.kPID===id && ha.kID===action &&
    ha.kIEn===true && ha.kHHF==='true' && ha.kStatic==='false' &&
    empty(ha.kData) && empty(ha.kVals) && JSON.stringify(page).split(JSON.stringify(action)).length===2;
}

function installed() {
  const root=path.join(process.env.APPDATA,'TouchPortal');
  const given=path.join(root,'plugins','fxhold','entry.tp');
  const page=path.join(root,'pages',title+'.tml');
  const expected=uniqueJSON(fs.readFileSync(path.join(__dirname,'entry.tp'),'utf8'));
  return expected.version===2 && expected.id===id && expected.categories[0].actions[0].id===action &&
    isDeepStrictEqual(expected,uniqueJSON(fs.readFileSync(given,'utf8'))) &&
    bound(uniqueJSON(fs.readFileSync(page,'utf8')));
}
async function live() {
  if (process.argv.length!==3 || !['--live','--live-extended','--page-check'].includes(process.argv[2])) throw Error();
  const pageOnly=process.argv[2]==='--page-check';
  const policy=process.argv[2]==='--live-extended'?extended:limits;
  if (!installed()) throw Error();
  const controller=new AbortController();
  const abort=()=>controller.abort();
  process.once('SIGINT',abort);
  process.once('SIGTERM',abort);
  const startedAt=new Date().toISOString();
  const result=await receive(net.connect(12136,'127.0.0.1'),{
    signal:controller.signal,pageOnly,policy,ready:page=>console.log('H02 bereit | '+page)
  });
  console.log(JSON.stringify({source:'touch-portal',startedAt,waitMs:pageOnly?0:policy.waitMs,...result}));
  const ok=pageOnly ? result.reason==='page-check' && result.mainPage==='lab' : result.confirmed;
  if (!ok) process.exitCode=1;
}
module.exports={receive,id,action,limits,extended,bound,installed};
if (require.main===module) live().catch(()=>{
  console.error('Kein Messstart. Modus, Manifest und Haltezuordnung prüfen.');
  process.exitCode=2;
});
