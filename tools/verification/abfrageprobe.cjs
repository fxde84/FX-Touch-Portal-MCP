'use strict';
// B09. Takt und Ausfallbehandlung nur im Testclient, kein Abo im Server.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {setTimeout:wait}=require('node:timers/promises');
const {connect}=require('../../tests/client.cjs');
const profile='media.demo.status';
const policy={minMs:250,maxMs:1000,bridgeMs:350,callMs:2500,totalMs:20000,maxCalls:12};
const folders=()=>fs.readdirSync('.build').filter(x=>x.startsWith('isolated-')).sort();

// Vorlauf und Rückstau überspringen, nie zwei offene Messungen.
function schedule() {
  let due=0, gap=policy.minMs, running=false, count=0, ended=false;
  return {
    start(ms) {
      if (ended || running || ms<due || ms>=policy.totalMs || count>=policy.maxCalls) return false;
      running=true;
      count++;
      return true;
    },
    finish(ms,ok) {
      assert.ok(running);
      running=false;
      gap=ok?policy.minMs:Math.min(gap*2,policy.maxMs);
      due=ms+gap;
      return gap;
    },
    stop(){ended=true;},
    get due(){return due;}
  };
}
function boundaries() {
  const plan=schedule();
  assert.ok(plan.start(0));
  assert.ok(!plan.start(1));
  assert.equal(plan.finish(350,false),500);
  assert.ok(!plan.start(849));
  assert.ok(plan.start(850));
  assert.equal(plan.finish(1200,false),1000);
  assert.ok(plan.start(12000)); // virtuelle Pause statt Standby am PC
  assert.ok(!plan.start(12000));
  assert.equal(plan.finish(12100,true),250);
  assert.ok(!plan.start(12100));
  assert.ok(plan.start(12350));
  plan.stop();
  plan.finish(12351,true);
  assert.ok(!plan.start(12601));
  const capped=schedule();
  for(let i=0;i<policy.maxCalls;i++) {
    assert.ok(capped.start(i*policy.minMs));
    capped.finish(i*policy.minMs,true);
  }
  assert.ok(!capped.start(policy.maxCalls*policy.minMs));
  assert.ok(!schedule().start(policy.totalMs));
}

async function main(){
  assert.deepEqual(process.argv.slice(2),['--simulation']);
  fs.mkdirSync('.build',{recursive:true});
  const before=folders();
  boundaries();
  const started=performance.now();
  const elapsed=()=>Math.floor(performance.now()-started);
  const runs=[['ok','stopped','stopped'],['missing','timeout','timeout'],
    ['old','stale-ticket'],['ok','stopped','stopped'],['offline','bridge-offline'],
    ['ok','stopped'],['missing','cancelled']];
  const poll=schedule(), results=[];
  let previousEnd=0;
  for (const [i,[fault,...expected]] of runs.entries()) {
    const server=await connect(fault,i%2===1);
    try {
      await server.client.listTools();
      let playback=null;
      for (const target of expected) {
        while (elapsed()<poll.due) await wait(poll.due-elapsed());
        const start=elapsed();
        assert.ok(poll.start(start));
        assert.ok(!poll.start(start));
        const controller=new AbortController();
        const abort=target==='cancelled'?setTimeout(()=>controller.abort(),100):null;
        let result;
        try {
          const answer=await server.call('get_states',{profile},{timeout:policy.callMs,signal:controller.signal});
          if(answer.error) {
            assert.equal(answer.valid,false);
            assert.equal(answer.state,undefined);
            result=answer.error;
          } else {
            assert.equal(answer.valid,true);
            assert.equal(answer.state.name,profile);
            result=answer.state.values.playback;
          }
        } catch(e) {
          if (!controller.signal.aborted) throw e;
          result='cancelled';
          poll.stop();
        } finally {clearTimeout(abort);}
        const end=elapsed();
        assert.equal(result,target);
        assert.ok(end-start<=policy.callMs);
        if(result==='timeout' || result==='stale-ticket') assert.ok(end-start>=policy.bridgeMs-5);
        if(result==='cancelled') assert.ok(end-start<policy.bridgeMs);
        const ok=result==='stopped';
        playback=ok?result:null;
        const gap=poll.finish(end,ok);
        const previous=results.at(-1);
        if (previous) assert.ok(start-previousEnd>=previous.nextGapMs);
        results.push({processNumber:i+1,fault,startMs:start,durationMs:end-start,result,playback,
          nextGapMs:result==='cancelled'?null:gap});
        previousEnd=end;
      }
    } finally { await server.close(); }
    assert.deepEqual(folders(),before);
  }
  assert.deepEqual(results.map(x=>x.nextGapMs),[250,250,500,1000,1000,250,250,500,250,null]);
  assert.ok(!poll.start(elapsed()+1000));
  assert.ok(elapsed()<=policy.totalMs);
  console.log(JSON.stringify({profile,source:'simulation',transport:'stdio',live:false,policy,
    virtualPause:'passed',processes:runs.length,calls:results.length,elapsedMs:elapsed(),results,
    cleanup:true,passed:true},null,2));
}
main().catch(e=>{console.error('B09 abgebrochen',e.stack?.match(/abfrageprobe\.cjs:(\d+)/)?.[1]??'');
  process.exitCode=1;});
