'use strict';
// BG-L01 · fünf Rundläufe unabhängig von einer Browserseite.
const {isDeepStrictEqual:same}=require('node:util');
const {setTimeout:wait}=require('node:timers/promises');
const {limits,localClient}=require('./probe.cjs');

async function series(query,pause){
  const report={startedAt:new Date().toISOString(),health:false,pings:0,roundtrips:0,
    repliesMs:[],completed:false,reason:null};
  const started=performance.now();
  const ask=name=>query(name,AbortSignal.timeout(limits.answer));
  try{
    if(!same(await ask('health'),{paired:true}))return {...report,reason:'health'};
    report.health=true;
    for(let i=0;i<5;i++){
      if(i)await wait(pause);
      report.pings++;
      if(!same(await ask('ping'),{name:'ping',reply:true,values:{}}))return {...report,reason:'ping'};
      report.roundtrips++;
      report.repliesMs.push(Math.round(performance.now()-started));
    }
    report.completed=true;
  }catch{report.reason='unavailable';}
  return report;
}

if(require.main===module)(async()=>{
  const mode=process.argv[2];
  if(process.argv.length!==3||!['--live','--check'].includes(mode))throw Error();
  if(mode==='--live'){
    const result=await series(localClient(),5000);
    console.log(JSON.stringify({source:'r002',...result}));
    if(!result.completed)process.exitCode=1;
    return;
  }
  const assert=require('node:assert/strict');
  const {simulate}=require('../../simulation/simulation.cjs');
  for(const [fault,reason,count] of [['ok',null,5],['old','ping',1],['missing','ping',1]]){
    const sim=await simulate(fault);
    try{
      const names=[];
      const report=await series((name,signal)=>{names.push(name);return sim.read(name,signal);},10);
      assert.equal(report.reason,reason);
      assert.equal(report.completed,!reason);
      assert.deepEqual(names,['health',...Array(count).fill('ping')]);
      assert.equal(sim.calls,count);
      assert.equal(report.roundtrips,reason?0:5);
    }finally{sim.close();}
  }
  const unhealthy=await series(async()=>({paired:false}),10);
  assert.equal(unhealthy.reason,'health');
  assert.equal(unhealthy.pings,0);
  const closed=await series(async()=>{throw Error('PRIVATE_MARKER');},10);
  assert.equal(closed.reason,'unavailable');
  assert.doesNotMatch(JSON.stringify(closed),/PRIVATE_MARKER/);
  console.log('5');
})().catch(()=>{console.error('Serie nicht verfügbar.');process.exitCode=2;});
