'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const {start,limits}=require('./probe.cjs');
const {simulate}=require('../../simulation/simulation.cjs');
const policy={ready:4000,run:4000,answer:1300,interval:10};
const mouse={isTrusted:true,detail:1,pointerType:'mouse'};
const key={isTrusted:true,detail:0,pointerType:''};

function model(origin){
  function target(){
    const listeners={};
    return {addEventListener:(name,fn)=>listeners[name]=fn,emit:(name,event)=>listeners[name](event)};
  }
  const elements=Object.fromEntries(['pad','left','right','focus','bar','prompt','stop','score'].map(k=>[k,target()]));
  const window=target(), document=target(), calls=[];
  const {pad,left,right}=elements;
  pad.setAttribute=()=>{};
  document.activeElement=pad;
  document.visibilityState='visible';
  document.hasFocus=()=>true;
  document.getElementById=k=>elements[k];
  let poll;
  const script=fs.readFileSync(__dirname+'/feld.js','utf8');
  assert.doesNotMatch(script,/\.focus\(|\.click\(|key(?:down|up|press)|client[XY]|screen[XY]|clipboard|localStorage/i);
  vm.runInNewContext(script,{window,document,AbortSignal,
    setInterval:fn=>{poll=fn;},clearInterval(){},
    setTimeout:(fn,delay)=>delay===750?setTimeout(fn,0):null,clearTimeout(){},
    fetch:(path,opts)=>{
      calls.push(path);
      return fetch(origin+path,{...opts,headers:{...opts.headers,Origin:origin}});
    }});
  return {window,document,poll:()=>poll(),calls,pad,left,right,
    activate:(type,where=pad)=>pad.emit('click',{...type,target:where})};
}
async function run(){
  const rows=[];
  const check=process.argv[2]==='--check';
  assert.ok(process.argv.length===3 && (check||process.argv[2]==='--simulation'));
  async function one(name,reason,test,fault='ok',timing=policy){
    const sim=await simulate(fault);
    const names=[];
    const query=async (profile,signal)=>{
      names.push(profile);
      if(name==='wrong-health')return {paired:false};
      if(name==='changed-session')throw Error('PRIVATE_MARKER');
      return sim.read(profile,signal);
    };
    const h=await start(query,{policy:timing});
    try{
      const browser=model(h.origin);
      const send=(path,headers={},extra={})=>fetch(h.origin+'/'+path,{method:'POST',
        headers:{'X-FX-Lab':'BG-L01',Origin:h.origin,...headers},...extra});
      await test(browser,send,h.origin);
      const r=await h.result;
      assert.equal(r.reason,reason,name);
      assert.equal(r.completed,reason===null);
      assert.equal(r.focus,reason===null?'retained':reason==='focus-lost'?'lost':null);
      assert.ok(names.every((n,i)=>n===(i?'ping':'health')) && names.length<=6);
      if(!reason){
        assert.equal(sim.calls,5);
        assert.equal(r.roundtrips,5);
        assert.equal(r.keyboardSteps,2);
        assert.equal(r.mouseTargets,2);
        assert.equal(browser.pad.className,'good');
      }
      assert.doesNotMatch(JSON.stringify(r),/PRIVATE_MARKER|secret|[a-f0-9]{48}/);
      const {startedAt,...result}=r;
      rows.push({name,...result});
    }finally{h.stop('cancelled');sim.close();}
  }
  await one('five-replies',null,async(b,send,origin)=>{
    const html=await fetch(origin+'/');
    assert.match(await html.text(),/Hintergrundprobe/);
    const js=await fetch(origin+'/feld.js');
    assert.match(await js.text(),/isTrusted/);
    assert.equal((await fetch(origin+'/start')).status,403);
    assert.equal((await send('start',{Origin:'https://example.invalid'})).status,403);
    assert.equal((await send('start',{'X-FX-Lab':'other'})).status,403);
    assert.equal((await send('start',{},{body:'PRIVATE_MARKER'})).status,403);
    for(const path of ['left','discord.target','done','start?test'])
      assert.equal((await send(path)).status,409);
    await b.activate({...mouse,isTrusted:false});
    await b.activate(key);
    assert.deepEqual(b.calls,[]);
    const first=b.activate(mouse);
    await b.activate(key);
    await first;
    assert.equal((await send('start')).status,409);
    await b.activate(mouse);
    await b.activate(key);
    await b.activate(mouse,b.right);
    await b.activate({...mouse,pointerType:'touch'},b.left);
    await b.activate(mouse,b.left);
    await b.activate(key);
    await b.activate(mouse,b.right);
    assert.deepEqual(b.calls,['/start','/space1','/left','/space2','/right','/done']);
  });
  const losses={
    'window-blur':b=>b.window.emit('blur'),
    'field-blur':b=>b.pad.emit('blur'),
    'hidden-tab':b=>{b.document.visibilityState='hidden';b.document.emit('visibilitychange');},
    'other-field':b=>{b.document.activeElement={};b.poll();},
    'no-focus':b=>{b.document.hasFocus=()=>false;b.poll();},
    'leave-page':b=>b.window.emit('pagehide')
  };
  for(const [name,lose] of Object.entries(losses)){
    await one(name,'focus-lost',async b=>{
      await b.activate(mouse);lose(b);await b.activate(key);
      assert.deepEqual(b.calls,['/start','/lost']);
    });
  }
  await one('stop','cancelled',async(b,send)=>{await b.activate(mouse);await send('stop');});
  await one('wrong-health','health',async(_,send)=>send('start'));
  await one('changed-session','unavailable',async(_,send)=>send('start'));
  await one('stale','ping',async(_,send)=>send('start'),'old');
  await one('lost-reply','ping',async(_,send)=>send('start'),'missing');
  await one('idle','expired',async()=>{},'ok',{...policy,ready:70});
  await one('too-slow','expired',async(_,send)=>send('start'),'ok',{...policy,run:250});
  const report={test:'BG-L01',source:'simulation',browser:'model',phone:null,limits,rows};
  if(check){
    assert.deepEqual(report,require('../../references/evidence/hintergrund-r001/offline.json'));
    console.log(rows.length+' Fälle im Modell und isolierten Transport bestanden.');
  }else console.log(JSON.stringify(report,null,2));
}
run().catch(e=>{console.error(e.message);process.exitCode=1;});
