'use strict';
const assert = require('node:assert/strict');
const {spawnSync} = require('node:child_process');
const {Client} = require('@modelcontextprotocol/client');
const {StdioClientTransport} = require('@modelcontextprotocol/client/stdio');
const {correlate,flow} = require('./editor.cjs');
const {read} = require('./wert.cjs');

const cases = {
  N05:'counter',N06:'counter',N07:'missing-tablet',N08:'missing-broadcast',
  N09:'late-broadcast',N10:'ambiguous-device',N11:'manual-change',N12:'session-changed',
  N13:'cancelled',N14:'conflict',N15:'foreign-device',N16:'ambiguous-broadcast',
  N17:'duplicate-trigger',N18:'counter',N19:null,N20:'denied',N21:'offline',
  N22:'late-tablet',N23:'stale-reply',N24:'wrong-start',N25:'order'
};

function localChecks() {
  const model = flow();
  assert.equal(model.invoke(false),false);
  assert.deepEqual(model.trace,[]);
  assert.equal(model.invoke(true),true);
  assert.equal(model.invoke(true),false);
  assert.equal(model.counter,1);
  assert.deepEqual(model.trace,['increment','go-B']);
  for (const ms of [-1,0,999,1000,1001]) {
    const evidence = {changes:[{previous:'A',page:'B',sameDevice:true,atMs:ms}],
      tablet:{page:'B',atMs:ms},devices:1,session:1};
    assert.equal(correlate(evidence).target,ms>=0 && ms<=1000 ? 'B':null);
  }
  for (const file of ['editor','editor-mcp']) {
    const child = spawnSync(process.execPath,['experiments/page-lab/'+file+'.cjs','--live'],
      {timeout:3000,windowsHide:true,encoding:'utf8'});
    assert.equal(child.status,2);
    assert.equal(child.stdout,'');
  }
}

async function checkValues(both,tool) {
  for (const ms of [-1,0,999,1000,1001]) {
    assert.equal(read('display-model','0',ms).value,ms>=0 && ms<=1000 ? 0:null);
  }
  for (const invalid of ['',false,' 0','01','-1','1x','0.1',-1,1.2,Number.MAX_SAFE_INTEGER+1]) {
    assert.equal(read('display-model',invalid,250).reason,'invalid');
  }
  assert.equal(read('counter-model','0',0).value,null);
  assert.equal(read('display-model','${value:demo}',250).value,null);

  // Abweichung, Bedingung, Aufrufe, Δ, Anzeige passt zum Ist, Rückweg versucht, Endstand
  const expected = {
    W01:[null,true,1,1,true,true,0],
    W02:[null,false,0,0,true,false,1],
    W03:['condition',false,1,1,true,false,2],
    W04:['start-missing',null,0,null,null,false,null],
    W05:['start-placeholder',null,0,null,null,false,null],
    W06:[null,null,1,1,true,true,1],
    W07:[null,null,1,-1,true,false,0],
    W08:['counter',null,1,0,true,false,0],
    W09:['counter',null,1,2,true,false,2],
    W10:['display-placeholder',null,1,1,null,true,0],
    W11:['display-missing',null,1,1,null,true,0],
    W12:['display-late',null,1,1,null,true,0],
    W13:['display-conflict',null,1,1,false,true,0],
    W14:['no-pulse',null,1,1,true,true,0],
    W15:['stuck-pulse',null,1,1,true,true,0],
    W16:['denied',null,0,0,true,false,0],
    W17:['user-change',null,1,1,true,false,2],
    W18:['counter-missing',null,1,null,null,false,1],
    W19:['restore-failed',null,1,1,true,true,1],
    W20:['user-change',null,1,1,true,false,1],
    W21:['counter-late',null,1,null,null,false,1]
  };
  assert.deepEqual(tool.inputSchema.properties.caseId.enum,Object.keys(expected));
  const values = [];
  for (const [caseId,row] of Object.entries(expected)) {
    const {attempt:a} = await both('simulate_value_button',{caseId});
    const {counter,display,feedback,restore} = a;
    assert.equal(a.id,caseId);
    assert.equal(a.retries,0);
    assert.deepEqual([a.firstDeviation,a.condition,a.actionCalls,counter.delta,
      display.matchesCounter,restore.attempted,restore.finalModelValue],row,caseId);
    assert.equal(a.allowed,!['W04','W05','W16'].includes(caseId));
    assert.equal(feedback.pressed,a.allowed && caseId!=='W14');
    assert.equal(feedback.backToReady,a.allowed && caseId!=='W15');
    assert.equal(counter.matches,!a.allowed || counter.delta===null ? null :
      !['W03','W08','W09'].includes(caseId));
    if (display.reason) assert.equal(display.value,null);
    if (counter.after.reason) assert.equal(counter.after.value,null);
    values.push(a);
  }
  const rejected = [{},{caseId:'N04'},{caseId:'W01',allowed:true},{caseId:'W06',value:'PRIVATE_MARKER'}];
  for (const args of rejected) {
    const result = await both('simulate_value_button',args);
    assert.deepEqual(result,{source:'simulation',live:false,error:'invalid-input'});
  }
  return {source:'simulation',transport:'stdio',cliMatches:true,live:false,
    calls:values.length+rejected.length,rejected:rejected.length,values};
}

async function checkHold(both,tool) {
  const expected = {
    H01:700,H02:'unexpected-type',H03:'missing-up',H04:'up-without-down',
    H05:'duplicate-down',H06:'duplicate-up',H07:'foreign-action',H08:'disconnect',
    H09:'new-session',H10:'foreign-plugin',H11:'invalid-data',H12:'invalid-time',
    H13:2000,H14:'deadline',H15:'ambiguous-device',H16:'cancelled',H17:'second-cycle',
    H18:'overflow',H19:'unsupported',H20:0,H21:'missing-down',H22:'unexpected-type',
    H23:'invalid-time',H24:'no-device'
  };
  assert.deepEqual(tool.inputSchema.properties.caseId.enum,Object.keys(expected));
  const attempts = [];
  for (const [caseId,outcome] of Object.entries(expected)) {
    const {attempt:a} = await both('simulate_hold',{caseId});
    assert.equal(a.id,caseId);
    assert.equal(a.confirmed,typeof outcome==='number',caseId);
    assert.equal(a.durationMs,a.confirmed?outcome:null,caseId);
    assert.equal(a.firstDeviation,a.confirmed?null:outcome,caseId);
    assert.equal(a.realTouch,'untested');
    assert.equal(a.retries,0);
    assert.ok(a.processed<=16);
    if (['H03','H08','H09','H14','H16'].includes(caseId)) {
      assert.equal(a.downMs,0);
      assert.equal(a.upMs,null);
    }
    if (['H15','H18','H19','H24'].includes(caseId)) assert.equal(a.processed,0);
    attempts.push(a);
  }
  const rejected=[{},{caseId:'H00'},{caseId:'H01',duration:700},{caseId:'H03',actionId:'PRIVATE_MARKER'}];
  for (const args of rejected) {
    assert.deepEqual(await both('simulate_hold',args),{source:'simulation',live:false,error:'invalid-input'});
  }
  return {source:'simulation',transport:'stdio',cliMatches:true,live:false,
    calls:attempts.length+rejected.length,rejected:rejected.length,attempts};
}

async function main() {
  localChecks();
  const client = new Client({name:'fx-editor-test',version:'0.3.0'});
  const transport = new StdioClientTransport({command:process.execPath,
    args:['experiments/page-lab/editor-mcp.cjs','--simulation'],stderr:'pipe'});
  let errors = 0, calls = 0;
  transport.stderr.on('data',()=>errors++);
  client.onerror = ()=>errors++;
  async function both(name,args={}) {
    const {structuredContent:data,isError,content} = await client.callTool({name,arguments:args});
    assert.equal(Boolean(isError),Boolean(data.error));
    assert.deepEqual(JSON.parse(content[0].text),data);
    const child = spawnSync(process.execPath,
      ['experiments/page-lab/editor.cjs','--simulation',name,JSON.stringify(args)],
      {timeout:5000,windowsHide:true,encoding:'utf8'});
    assert.equal(child.stderr,'');
    assert.equal(child.status,data.error?1:0);
    assert.deepEqual(JSON.parse(child.stdout),data);
    assert.equal(data.source,'simulation');
    assert.equal(data.live,false);
    calls++;
    return data;
  }
  const controls = [];
  let attempts,navigationCalls,valueReport,holdReport;
  try {
    await client.connect(transport,{timeout:5000});
    const {tools} = await client.listTools();
    assert.deepEqual(tools.map(t=>t.name),['compare_navigation','simulate_navigation','simulate_value_button','simulate_hold']);
    assert.ok(tools.every(t=>t.inputSchema.additionalProperties===false && t.annotations.readOnlyHint));
    ({attempts} = await both('compare_navigation'));
    assert.deepEqual(attempts.map(a=>[a.trigger,a.counter.delta,a.editor.page,a.editor.dialog,
      a.device.target,a.fullPressConfirmed]),[
      ['selection',null,'B',null,'B',false],
      ['showDesktop',null,'B','closed','B',false],
      ['runSecondLine',null,'A','open','B',false],
      ['press',1,null,null,'B',true]
    ]);
    const ids = [...attempts.map(a=>a.id),...Object.keys(cases)];
    assert.deepEqual(tools[1].inputSchema.properties.caseId.enum,ids);
    for (const [i,caseId] of ids.entries()) {
      const {attempt:a} = await both('simulate_navigation',{caseId});
      assert.equal(a.testNumber,i+1);
      assert.deepEqual(a.start,{editor:'A',device:'A',counter:0,session:1});
      assert.equal(a.realTouch,'untested');
      assert.equal(a.retries,0);
      assert.equal(a.fullPressConfirmed,caseId==='N04');
      assert.equal(a.flowConfirmed,['N04','N19'].includes(caseId));
      if (i<4) {
        assert.deepEqual(a,attempts[i]);
        assert.deepEqual(a.trace,i===3?['increment','go-B']:[]);
        continue;
      }
      assert.equal(a.firstDeviation,cases[caseId],caseId);
      if (a.device.reason) assert.equal(a.device.target,null);
      if (caseId==='N05') assert.equal(a.counter.delta,0);
      if (caseId==='N06') assert.equal(a.counter.delta,2);
      if (caseId==='N17') {
        assert.equal(a.duplicateBlocked,true);
        assert.equal(a.counter.delta,1);
      }
      if (caseId==='N18' || caseId==='N19') assert.equal(a.bridge.reply,true);
      if (caseId==='N19') assert.deepEqual(a.trace,attempts[3].trace);
      if (['N13','N18','N20','N21','N23'].includes(caseId)) assert.deepEqual(a.trace,[]);
      controls.push(a);
    }
    for (const [name,args] of [['compare_navigation',{page:'B'}],['simulate_navigation',{caseId:'N00'}],
      ['simulate_navigation',{caseId:'N04',deviceId:'PRIVATE_MARKER'}],['trigger_action',{}]]) {
      const result = await both(name,args);
      assert.equal(result.error,name==='trigger_action'?'permission-denied':'invalid-input');
      assert.doesNotMatch(JSON.stringify(result),/PRIVATE_MARKER/);
    }
    navigationCalls = calls;
    valueReport = await checkValues(both,tools[2]);
    assert.equal(calls-navigationCalls,valueReport.calls);
    holdReport = await checkHold(both,tools[3]);
    assert.equal(calls-navigationCalls-valueReport.calls,holdReport.calls);
  } finally { await client.close(); }
  assert.equal(errors,0);
  const report = {source:'simulation',transport:'stdio',cliMatches:true,calls:navigationCalls,live:false,attempts,controls};
  assert.doesNotMatch(JSON.stringify([report,valueReport,holdReport]),/deviceId|PRIVATE_MARKER|session.json|[0-9a-f]{48}/);
  if (process.argv[2]==='--check') {
    assert.deepEqual(report,require('../../references/evidence/r004/editor-navigation.json'));
    assert.deepEqual(valueReport,require('../../references/evidence/wert-r001/offline.json'));
    assert.deepEqual(holdReport,require('../../references/evidence/plugin-r001/halten.json'));
    console.log('25 Navigations-, 21 Wert- und 24 Haltefälle, '+calls+' Aufrufe je Zugang, drei Belege bestätigt.');
  } else {
    const output=process.argv[2]==='--values'?valueReport:process.argv[2]==='--hold'?holdReport:report;
    console.log(JSON.stringify(output,null,2));
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
