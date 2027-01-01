'use strict';
// CX-L03 · Zeitgrenzen im Modell und zwei Serien über dieselbe echte stdio-Verbindung.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {setTimeout:wait}=require('node:timers/promises');
const {Client}=require('@modelcontextprotocol/client');
const {StdioClientTransport}=require('@modelcontextprotocol/client/stdio');
const {createHostService,createService,hostTools,tools}=require('../../modules/connection/service.cjs');
const {fixture}=require('./mcp-test.cjs');

const get=(svc,series=1)=>svc.call('run_connection_test',{series});
const ping={name:'ping',reply:true,values:{}};

async function boundaries(){
  let time=0,opens=0,pings=0;
  const open=()=>{opens++;return async name=>{
    if(name==='health')return {paired:true};
    pings++;
    return ping;
  };};
  const svc=await createHostService(open,()=>time);
  const old=await createService(open,()=>time);
  try{
    assert.deepEqual(Object.keys(tools[0].inputSchema.properties),[]);
    assert.deepEqual(Object.keys(hostTools[0].inputSchema.properties),['series']);
    assert.equal((await get(old)).error,'invalid-input');
    for(const n of [0,-1,'1',null,1.5,Number.MAX_SAFE_INTEGER+1])
      assert.equal((await get(svc,n)).error,'invalid-input');
    assert.equal((await get(svc,2)).error,'invalid-series');
    assert.equal(opens,0);
    for(const [index,at] of [0,10000,20000,30000,40000].entries()){
      time=at;
      const result=await get(svc);
      assert.equal(result.sequence,index+1);
      assert.equal(result.dispatch,'confirmed');
      assert.equal(result.series,1);
    }
    assert.equal((await get(svc)).error,'limit');
    time=59999;
    assert.equal((await get(svc,2)).retryAfterMs,1);
    time=60000;
    assert.equal((await get(svc)).nextSeries,2);
    assert.equal((await get(svc,3)).error,'invalid-series');
    assert.equal(pings,5);
    assert.equal((await get(svc,2)).sequence,1);
    time=65000;
    const early=await get(svc,2);
    assert.equal(early.error,'rate-limit');
    assert.equal(early.retryAfterMs,5000);
    assert.equal((await svc.call('run_connection_test',{})).error,'invalid-series');
    time=70000;
    assert.equal((await get(svc,2)).sequence,2);
    time=119000;
    const health=await svc.call('get_status',{series:2});
    assert.equal(health.roundtrip,'untested');
    assert.equal(health.sequence,3);
    time=120000;
    assert.equal((await get(svc,3)).retryAfterMs,4000);
    time=124000;
    assert.equal((await get(svc,3)).sequence,1);
    assert.equal(opens,3);
    assert.equal(pings,8);
  }finally{svc.close();old.close();}

  let complete;
  const blocked=await createHostService(()=>async name=>name==='health'?
    {paired:true}:new Promise(resolve=>{complete=resolve;}),()=>time);
  try{
    const pending=get(blocked);
    await Promise.resolve();
    time+=60000;
    assert.equal((await get(blocked,2)).error,'busy');
    complete(ping);
    const late=await pending;
    assert.equal(late.error,'timeout');
    assert.equal(late.dispatch,'unknown');
    assert.equal((await get(blocked,2)).error,'cancelled');
  }finally{blocked.close();}

  for(const key of ['session','events']){
    await fixture('ok',async fixture=>{
      const saved={APPDATA:process.env.APPDATA,LOCALAPPDATA:process.env.LOCALAPPDATA};
      const next=await createHostService(undefined,()=>time);
      try{
        Object.assign(process.env,fixture.env);
        assert.equal((await get(next)).roundtrip,'passed');
        time+=60000;
        if(key==='events') fs.appendFileSync(fixture.events,'changed');
        else fs.writeFileSync(fixture.session,JSON.stringify({secret:'0'.repeat(48),port:1}));
        const reply=await get(next,2);
        assert.equal(reply.error,'bridge-offline');
        assert.equal((await get(next,2)).error,'cancelled');
        assert.equal(fixture.sim.calls,1);
      }finally{
        next.close();
        for(const [k,v] of Object.entries(saved)){
          if(v===undefined)delete process.env[k];else process.env[k]=v;
        }
      }
    });
  }
}

async function stdio(){
  await fixture('ok',async ({sim,env})=>{
    const transport=new StdioClientTransport({command:process.execPath,env,stderr:'pipe',
      args:[path.join(__dirname,'../../mcp.cjs'),'--host-rundlauf']});
    const client=new Client({name:'fx-serien-test',version:'1.0.0'});
    let errors=0;
    transport.stderr.on('data',()=>errors++);
    client.onerror=()=>errors++;
    const order=[];
    const send=async args=>{
      const r=await client.callTool({name:'run_connection_test',arguments:args},{timeout:8000});
      const data=r.structuredContent;
      assert.deepEqual(JSON.parse(r.content[0].text),data);
      assert.equal(Boolean(r.isError),Boolean(data.error));
      assert.doesNotMatch(JSON.stringify(r),/PRIVATE_MARKER|session\.json|secret|127\.0\.0\.1|[a-f0-9]{48}/i);
      return data;
    };
    let pid;
    try{
      await client.connect(transport,{timeout:5000});
      pid=transport.pid;
      assert.ok(pid);
      assert.deepEqual((await client.listTools()).tools.map(t=>t.name),['get_status','run_connection_test','get_capabilities']);
      let first;
      for(let i=1;i<=7;i++){
        if(i>1)await wait(i===6?Math.max(5150,first+61000-performance.now()):5150);
        const second=i>5;
        const data=await send(second?{series:2}:{});
        if(i===1)first=performance.now();
        assert.equal(data.revision,'host-r002');
        assert.equal(data.paired,true);
        assert.equal(data.roundtrip,'passed');
        assert.equal(data.dispatch,'confirmed');
        assert.equal(data.valid,true);
        assert.equal(data.series,second?2:1);
        assert.equal(data.sequence,second?i-5:i);
        order.push([data.series,data.sequence]);
        assert.equal(transport.pid,pid);
        if(i===5){
          assert.equal((await send({})).error,'limit');
          assert.equal((await send({series:2})).error,'rate-limit');
        }
        if(i===6)assert.equal((await send({series:1})).error,'invalid-series');
        assert.equal(sim.calls,i);
      }
    }finally{await client.close();}
    assert.equal(errors,0);
    assert.equal(transport.pid,null);
    console.log(JSON.stringify({test:'CX-L03',source:'isolated-simulation',transport:'stdio',
      sameProcess:true,order,pings:sim.calls,blocked:['limit','rate-limit','invalid-series'],closed:true}));
  });
}

async function run(){
  assert.equal(process.argv.length,3);
  assert.ok(['--check','--stdio'].includes(process.argv[2]));
  await boundaries();
  if(process.argv[2]==='--stdio')await stdio();
  else console.log('Zeitgrenzen, Abbruch, Reihenfolge, Sitzung und Ereignisse isoliert bestanden.');
}
run().catch(e=>{console.error('Serienprüfung fehlgeschlagen',e.name,e.code,
  e.stack?.split('\n').filter(l=>l.includes('serien-test.cjs')).map(l=>l.match(/:\d+:\d+/)?.[0]));
  process.exitCode=1;});
