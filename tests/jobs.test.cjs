'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {randomUUID}=require('node:crypto');
const {setImmediate:tick,setTimeout:wait}=require('node:timers/promises');
const {Client}=require('@modelcontextprotocol/client');
const {StdioClientTransport}=require('@modelcontextprotocol/client/stdio');
const {createService}=require('../modules/jobs/simulation.cjs');

test('Reihenfolge, Wiederholungen und Abbruch ohne parallele Ausführung',async t=>{
  let time=0;
  const calls=[];
  const svc=await createService(()=>({close(){},call(name,args,signal){
    assert.equal(name,'run_test');
    calls.push(args.testId);
    return new Promise(resolve=>signal.addEventListener('abort',()=>resolve({error:'cancelled'})));
  }}),()=>time);
  t.after(svc.close);
  const a={jobId:randomUUID()}, b={jobId:randomUUID()}, c={jobId:randomUUID()};
  const submit=(id,testId='D01')=>svc.call('submit_job',{...id,testId});
  assert.equal(submit(a).state,'queued');
  assert.equal(submit(a).ahead,0);
  assert.equal(submit(a,'M01').error,'job-conflict');
  assert.equal(submit(b).ahead,1);
  assert.equal(submit(c,'M01').ahead,2);
  assert.equal(svc.call('cancel_job',b).state,'cancelled');
  await tick();
  assert.deepEqual(calls,['D01']);
  assert.equal(svc.call('cancel_job',a).state,'cancelled');
  await tick(); await tick();
  assert.deepEqual(calls,['D01','M01']);
  assert.equal(submit(a).state,'cancelled');
  for(let i=0;i<13;i++) assert.equal(submit({jobId:randomUUID()}).state,'queued');
  assert.equal(submit({jobId:randomUUID()}).error,'queue-full');
  time=300000;
  assert.equal(svc.call('get_job',a).error,'job-not-found');
});

test('Zeitlimit beendet laufende und wartende Simulationen',async t=>{
  const svc=await createService(()=>({close(){},call:(_,args,signal)=>
    new Promise(resolve=>signal.addEventListener('abort',resolve))}),undefined,25);
  t.after(svc.close);
  const ids=[randomUUID(),randomUUID()];
  for (const jobId of ids) svc.call('submit_job',{jobId,testId:'D01'});
  await wait(60);
  for (const jobId of ids) assert.equal(svc.call('get_job',{jobId}).state,'timeout');
});

test('MCP-Aufträge erlauben ausschließlich feste simulierte Prüfungen',async t=>{
  const client=new Client({name:'job-test',version:'1'});
  await client.connect(new StdioClientTransport({command:process.execPath,args:['mcp.cjs','--jobs-simulation']}));
  t.after(()=>client.close());
  const call=async(name,args)=>(await client.callTool({name,arguments:args})).structuredContent;
  const id={jobId:randomUUID()};
  assert.equal((await call('submit_job',{...id,testId:'discord.target'})).error,'invalid-input');
  assert.equal((await call('run_connection_test',{})).error,'permission-denied');
  assert.equal((await call('submit_job',{...id,testId:'D01'})).state,'queued');
  let job;
  for(let i=0;i<100;i++){
    job=await call('get_job',id);
    if(job.state==='completed') break;
    await wait(20);
  }
  assert.equal(job.state,'completed');
  assert.equal(job.result.report.outcome,'passed');
  assert.equal(job.result.report.source,'simulation');
});
