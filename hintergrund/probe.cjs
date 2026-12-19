'use strict';
// BG-L01: ein privates Prüffeld, ein Durchlauf, ausschließlich health und ping.
const fs=require('node:fs');
const http=require('node:http');
const path=require('node:path');
const {isDeepStrictEqual:same}=require('node:util');
const {createHash}=require('node:crypto');
const {setTimeout:wait}=require('node:timers/promises');
const core=require('../fxtest/core.cjs');

const steps=['start','space1','left','space2','right','done'];
const limits={ready:480000,run:120000,answer:6500,interval:400};
const sha=file=>createHash('sha256').update(fs.readFileSync(file)).digest('hex');
function localClient(binding){
  const root=path.join(process.env.APPDATA,'TouchPortal');
  const files=path.join(root,'plugins','fxtest');
  const old=require('../pruefnachweise/uebergang/quellabgleich.json');
  const reference=path.join(__dirname,'../referenz/r002-entry.json');
  const eventFile=path.join(root,'events.dat'), startHash=sha(eventFile);
  const dir=core.folder(), session=JSON.parse(fs.readFileSync(core.session(dir)));
  const matches=()=>['entry.tp','core.cjs','profiles.json'].every(f=>
    sha(path.join(files,f))===(f==='entry.tp'?sha(reference):old.find(x=>x.ziel==='fxtest/'+f).sha256));
  if(!matches())throw Error();
  // Zwischen Host-Messreihen nur einen Vergleichswert im Speicher behalten.
  if(binding){
    const fingerprint=createHash('sha256').update(startHash).update(JSON.stringify(session)).digest('hex');
    if(binding.fingerprint && binding.fingerprint!==fingerprint)throw Error();
    binding.fingerprint=fingerprint;
  }
  return async(name,signal)=>{
    if(!['health','ping'].includes(name)||sha(eventFile)!==startHash||!matches())throw Error();
    const response=await core.query(dir,name,false,signal,session);
    if(!same(session,JSON.parse(fs.readFileSync(core.session(dir))))||sha(eventFile)!==startHash)throw Error();
    return response;
  };
}

async function start(query,{policy=limits,source='simulation'}={}){
  const assets=new Map([['/',['text/html','index.html']],['/feld.js',['text/javascript','feld.js']]]);
  let origin, timer, busy=false, ended=false, index=0, last=-Infinity, resolve;
  const result=new Promise(r=>resolve=r);
  const signal=new AbortController();
  const report={source,startedAt:null,health:false,pings:0,roundtrips:0,
    keyboardSteps:0,mouseTargets:0,focus:null,completed:false,reason:null};
  const server=http.createServer({maxHeaderSize:4096,requestTimeout:3000,headersTimeout:3000},handle);
  server.maxConnections=6;
  function stop(reason){
    if(ended)return;
    ended=true;
    clearTimeout(timer);
    signal.abort();
    report.reason=reason;
    report.completed=reason===null;
    if(!reason)report.focus='retained';
    if(reason==='focus-lost')report.focus='lost';
    server.close(()=>resolve({...report}));
    const drain=setTimeout(()=>server.closeAllConnections(),600);
    drain.unref();
  }
  function arm(delay){clearTimeout(timer);timer=setTimeout(()=>stop('expired'),delay);}
  async function ask(name){
    return query(name,AbortSignal.any([signal.signal,AbortSignal.timeout(policy.answer)]));
  }
  async function handle(req,res){
    res.setHeader('Cache-Control','no-store');
    res.setHeader('X-Content-Type-Options','nosniff');
    res.setHeader('Referrer-Policy','no-referrer');
    res.setHeader('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; form-action 'none'; base-uri 'none'");
    const send=(code,body='')=>{res.writeHead(code);res.end(body);};
    if(ended||'http://'+req.headers.host!==origin||req.headers['transfer-encoding']||
        Number(req.headers['content-length']||0)!==0)return send(403);
    if(req.method==='GET' && assets.has(req.url)){
      const [type,file]=assets.get(req.url);
      res.setHeader('Content-Type',type+'; charset=utf-8');
      return send(200,fs.readFileSync(path.join(__dirname,file)));
    }
    if(req.method!=='POST'||req.headers.origin!==origin||req.headers['x-fx-lab']!=='BG-L01')
      return send(403);
    if(req.url==='/lost'||req.url==='/stop'){
      send(204);return stop(req.url==='/lost'?'focus-lost':'cancelled');
    }
    if(busy||req.url!=='/'+steps[index])return send(409);
    busy=true;
    res.on('close',()=>{if(!res.writableFinished)stop('disconnected');});
    try{
      if(index===0){
        report.startedAt=new Date().toISOString();
        arm(policy.run);
        const health=await ask('health');
        if(ended)return;
        if(!same(health,{paired:true})){send(503);return stop('health');}
        report.health=true;
      }
      if(steps[index]==='done'){
        send(204);return stop(null);
      }
      if(index===1||index===3)report.keyboardSteps++;
      if(index===2||index===4)report.mouseTargets++;
      await wait(Math.max(0,policy.interval-(performance.now()-last)),null,{signal:signal.signal});
      if(ended)return;
      report.pings++;
      const reply=await ask('ping');
      if(ended)return;
      if(!same(reply,{name:'ping',reply:true,values:{}})){send(503);return stop('ping');}
      last=performance.now();
      report.roundtrips++;
      index++;
      send(204);
    }catch{
      if(!ended){send(503);stop('unavailable');}
    }finally{busy=false;}
  }
  server.listen(0,'127.0.0.1');
  await require('node:events').once(server,'listening');
  origin='http://127.0.0.1:'+server.address().port;
  arm(policy.ready);
  return {origin,result,stop};
}
module.exports={start,limits,localClient};
if(require.main===module)(async()=>{
  if(process.argv.length!==3||process.argv[2]!=='--live')throw Error();
  const run=await start(localClient(),{source:'r002'});
  for(const name of ['SIGINT','SIGTERM'])process.once(name,()=>run.stop('cancelled'));
  console.log(run.origin);
  const outcome=await run.result;
  console.log(JSON.stringify(outcome));
  if(!outcome.completed)process.exitCode=1;
})().catch(()=>{console.error('Kein Messstart. Lokale Installation und Sitzung prüfen.');process.exitCode=2;});
