'use strict';
const assert=require('node:assert/strict');
const {createHostService,tools}=require('../../modules/connection/service.cjs');
const {simulate}=require('../../simulation/simulation.cjs');
const {spawnSync}=require('node:child_process');

async function run(){
  assert.deepEqual(process.argv.slice(2),['--check']);
  assert.deepEqual(tools.map(x=>x.name),['get_status','run_connection_test']);
  const sim=await simulate();
  let time=0,opens=0;
  const make=()=>createHostService(()=>{opens++;return sim.read;},()=>time);
  const api=await make();
  const status=svc=>svc.call('run_connection_test',{});
  try {
    assert.equal((await api.call('get_states',{profile:'discord.target'})).error,'permission-denied');
    assert.equal((await api.call('get_status',{roundtrip:true,confirm:true})).error,'invalid-input');
    time+=120000;
    assert.equal(opens,0);
    const first=await status(api);
    assert.equal(first.mode,'host-rundlauf');
    assert.equal(first.roundtrip,'passed');
    assert.equal(first.sequence,1);
    assert.equal((await status(api)).error,'rate-limit');
    time+=60000;
    assert.equal((await status(api)).error,'limit');
    assert.equal(sim.calls,1);
    const next=await make();
    try {
      for(let i=1;i<=5;i++){
        assert.equal((await status(next)).sequence,i);
        time+=5000;
      }
      assert.equal((await status(next)).error,'limit');
      assert.equal(sim.calls,6);
      assert.equal(opens,2);
    } finally {next.close();}
    assert.equal((await status(next)).error,'cancelled');
    for(const argv of [['mcp.cjs','--host-rundlauf','ok'],['cli.cjs','--host-rundlauf','get_status','{}']]){
      const proc=spawnSync(process.execPath,argv,{encoding:'utf8',timeout:3000,windowsHide:true});
      assert.ok([1,2].includes(proc.status));
      assert.equal(proc.stdout,'');
    }
    console.log('Hostmodus isoliert bestanden. Keine reale Sitzung.');
  }finally{api.close();sim.close();}
}
run().catch(()=>{console.error('Hostprüfung fehlgeschlagen.');process.exitCode=1;});
