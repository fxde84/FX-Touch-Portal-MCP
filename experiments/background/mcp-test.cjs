'use strict';
// Reale stdio-Prozesse, aber nur isolierte Dateien und simulierte Ping-Gegenstelle.
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const {spawnSync}=require('node:child_process');
const {simulate}=require('../../simulation/simulation.cjs');
const {createService,createHostService,policy}=require('../../modules/connection/service.cjs');
const {connection,series}=require('./mcp-serie.cjs');
const {setTimeout:wait}=require('node:timers/promises');
const root=path.resolve(__dirname,'../..');
const clean=data=>assert.doesNotMatch(JSON.stringify(data),/PRIVATE_MARKER|session\.json|secret|127\.0\.0\.1|[a-f0-9]{48}/i);

async function fixture(fault,fn) {
  const sim=await simulate(fault);
  const dir=path.join(sim.dir,'fixture');
  const app=path.join(dir,'TouchPortal');
  const mod=path.join(app,'plugins','fxtest');
  const local=path.join(dir,'fx-tp-test');
  const session=path.join(local,'session.json');
  const events=path.join(app,'events.dat');
  try {
    assert.equal(path.dirname(sim.dir),path.join(root,'.build'));
    fs.mkdirSync(dir);
    fs.mkdirSync(mod,{recursive:true});
    fs.mkdirSync(local);
    fs.writeFileSync(events,'synthetic');
    fs.copyFileSync(path.join(sim.dir,'session.json'),session);
    fs.copyFileSync(path.join(root,'references','r002-entry.json'),path.join(mod,'entry.tp'));
    for (const f of ['core.cjs','profiles.json']) {
      const file=fs.readFileSync(path.join(root,'references/r002/fxtest',f));
      fs.writeFileSync(path.join(mod,f),file);
    }
    await fn({sim,env:{APPDATA:dir,LOCALAPPDATA:dir},session,events,mod});
  } finally {
    if (path.dirname(dir)===sim.dir && path.dirname(sim.dir)===path.join(root,'.build'))
      fs.rmSync(dir,{recursive:true,force:true});
    sim.close();
    assert.ok(!fs.existsSync(sim.dir));
  }
}

async function checkDispatch(){
  const ping={name:'ping',reply:true,values:{}};
  for(const create of [createService,createHostService]){
    for(const [fault,dispatch] of [
      ['health','not-sent'],['connect','not-sent'],['lost','unknown'],
      ['late','unknown'],['bad','unknown'],['busy','not-sent'],['ok','confirmed']
    ]){
      let time=0,writes=0;
      const query=async(name,signal,beforeWrite)=>{
        if(name==='health'){
          assert.equal(beforeWrite,undefined);
          if(fault==='health')throw Error('offline');
          return {paired:true};
        }
        if(fault==='connect')throw Error('offline');
        beforeWrite();
        writes++;
        if(fault==='lost')throw Error('closed');
        if(fault==='late')time=policy.lifetimeMs;
        if(fault==='bad')return {...ping,extra:true};
        if(fault==='busy')return {error:'busy'};
        return ping;
      };
      query.tracksWrite=true;
      const api=await create(()=>query,()=>time);
      try{
        const result=await api.call('run_connection_test',{});
        assert.equal(result.dispatch,dispatch,fault);
        assert.equal(result.valid,fault==='ok');
        assert.equal(result.roundtrip,fault==='health'?'untested':fault==='ok'?'passed':'failed');
        if(fault==='late')assert.equal(result.error,'timeout');
        if(fault!=='ok'){
          const stopped=await api.call('run_connection_test',{});
          assert.equal(stopped.error,'cancelled');
          assert.equal(stopped.dispatch,'not-sent');
        }
        assert.equal(writes,['health','connect'].includes(fault)?0:1);
      }finally{api.close();}
    }
  }
}

async function run(){
  const check=process.argv[2]==='--check';
  assert.ok(process.argv.length===3 && (check || process.argv[2]==='--simulation'));
  const rows=[];
  await checkDispatch();
  const pass=name=>rows.push(name);
  const args={};
  const get=client=>client.call('run_connection_test',args);
  const ping={name:'ping',reply:true,values:{}};
  const ok=async name=>name==='health'?{paired:true}:ping;
  let time=0;
  const service=fn=>createService(()=>fn,()=>time);
  const limited=await service(ok);
  for (let i=1;i<=5;i++) {
    assert.equal((await get(limited)).sequence,i);
    time+=4999;
    if (i<5) assert.equal((await get(limited)).error,'rate-limit');
    time++;
  }
  assert.equal((await get(limited)).error,'limit');
  limited.close();
  pass('limit-five-and-spacing');
  const expired=await service(ok);
  time+=60000;
  assert.equal((await get(expired)).error,'limit');
  expired.close();
  pass('lifetime');
  for(const [name,value,error] of [['busy',{error:'busy'},'busy'],
    ['unknown',{error:'PRIVATE_MARKER'},'invalid-state'],
    ['extra',{...ping,other:'PRIVATE_MARKER'},'invalid-state']]){
    const api=await service(async n=>n==='health'?{paired:true}:value);
    const result=await get(api);
    clean(result);
    assert.equal(result.error,error);
    assert.equal((await get(api)).error,'cancelled');
    pass('reply-'+name);
  }
  for(const abort of ['caller','close']){
    const controller=new AbortController();
    const api=await service(async (name,signal)=>{
      if(name==='health')return {paired:true};
      await wait(500,null,{signal});
      return ping;
    });
    const first=api.call('run_connection_test',args,controller.signal);
    assert.equal((await get(api)).error,'busy');
    if(abort==='caller')controller.abort();else api.close();
    assert.equal((await first).error,'cancelled');
    pass('abort-'+abort);
  }
  await fixture('ok',async({sim,env})=>{
    for(const a of [['mcp.cjs'],['mcp.cjs','--live'],['mcp.cjs','--live-rundlauf','ok'],
      ['mcp.cjs','--simulation','--live-rundlauf'],['cli.cjs','--live-rundlauf','get_status','{}'],
      ['experiments/background/mcp-serie.cjs'],['experiments/background/mcp-serie.cjs','--live-rundlauf','extra']]){
      const proc=spawnSync(process.execPath,a,{env:{...process.env,...env},cwd:root,
        encoding:'utf8',timeout:3000,windowsHide:true});
      assert.ok([1,2].includes(proc.status));
      assert.equal(proc.stdout,'');
      clean(proc.stderr);
    }
    pass('reject-seven-starts');
    const client=connection(env);
    try {
      assert.deepEqual((await client.init()).tools,['get_status','run_connection_test','get_capabilities']);
      for(const name of ['get_states','list_profiles','run_test','get_test_report','trigger_action']){
        const denied=await client.call(name,{profile:'discord.target'});
        assert.equal(denied.error,'permission-denied');
        clean(denied);
      }
      for(const bad of [{roundtrip:true},{roundtrip:1},{...args,confirm:true},{...args,profile:'PRIVATE_MARKER'}]){
        const invalid=await client.call('get_status',bad);
        assert.equal(invalid.error,'invalid-input');
        clean(invalid);
      }
      pass('reject-tools-and-fields');
      const health=await client.call('get_status',{});
      assert.equal(health.sequence,1);
      assert.equal(health.paired,true);
      assert.equal(health.roundtrip,'untested');
      assert.equal('dispatch' in health,false);
      const limited=await get(client);
      assert.equal(limited.error,'rate-limit');
      assert.equal(limited.dispatch,'not-sent');
      assert.equal(sim.calls,0);
      pass('health-no-ping');
    } finally {assert.deepEqual(await client.close(),{closed:true,errors:0});}
  });
  for (const fault of ['old','missing']) {
    await fixture(fault,async({env,sim})=>{
      const result=await series(env);
      clean(result);
      assert.equal(result.completed,false);
      assert.equal(result.reason,fault==='old'?'stale-ticket':'timeout');
      assert.equal(sim.calls,1);
      assert.equal(result.toolCalls,1);
      assert.deepEqual(result.cleanup,{closed:true,errors:0});
      pass('no-retry-'+fault);
    });
  }
  for (const fault of ['session','manifest','events','missing-session']){
    await fixture('ok',async({env,sim,session,mod,events})=>{
      const client=connection(env);
      try {
        if(fault==='missing-session')fs.unlinkSync(session);
        await client.init();
        if (fault!=='missing-session'){
          const success=await get(client);
          assert.equal(success.roundtrip,'passed');
          assert.equal(success.dispatch,'confirmed');
          if(fault==='session')fs.writeFileSync(session,JSON.stringify({secret:'0'.repeat(48),port:1}));
          if(fault==='manifest')fs.appendFileSync(path.join(mod,'entry.tp'),'PRIVATE_MARKER');
          if(fault==='events')fs.appendFileSync(events,'PRIVATE_MARKER');
          await wait(5010);
        }
        const result=await get(client);
        clean(result);
        assert.equal(result.error,'bridge-offline');
        assert.equal(result.dispatch,'not-sent');
        assert.equal((await get(client)).error,'cancelled');
        assert.equal(sim.calls,fault==='missing-session'?0:1);
        pass('guard-'+fault);
      } finally {assert.deepEqual(await client.close(),{closed:true,errors:0});}
    });
  }
  await fixture('ok',async({env,sim})=>{
    const report=await series(env);
    clean(report);
    assert.equal(report.reason,null);
    assert.equal(report.completed,true);
    assert.equal(report.paired,5);
    assert.equal(report.toolCalls,5);
    assert.equal(report.roundtrips,5);
    assert.equal(sim.calls,5);
    assert.ok(report.repliesMs.slice(1).every((ms,i)=>ms-report.repliesMs[i]>=5000));
    assert.deepEqual(report.cleanup,{closed:true,errors:0});
    pass('stdio-five-answers-and-close');
  });
  const result={test:'MCP-L01',source:'isolated-simulation',installed:false,
    transport:'stdio',protocol:'initialize',tools:['get_status','run_connection_test','get_capabilities'],policy,rows};
  if(check){
    const historical=require('../../references/evidence/mcp-live-r001/offline.json');
    assert.deepEqual(result,{...historical,tools:['get_status','run_connection_test','get_capabilities']});
    console.log(rows.length+' isolierte Fälle bestanden.');
  }else console.log(JSON.stringify(result,null,2));
}
module.exports={fixture};
if(require.main===module)run().catch(err=>{
  console.error('Prüfung fehlgeschlagen',err.name,err.code,err.stack?.split('\n').filter(l=>l.includes('mcp-test.cjs')).map(l=>l.match(/:\d+:\d+/)?.[0]));
  process.exitCode=1;
});
