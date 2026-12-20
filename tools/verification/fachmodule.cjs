'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {spawnSync} = require('node:child_process');
const {Client} = require('@modelcontextprotocol/client');
const {StdioClientTransport} = require('@modelcontextprotocol/client/stdio');
const {connect} = require('../../tests/client.cjs');
const {evaluateTool} = require('../../modules/connection/tool-status.cjs');
const {createModel} = require('../../experiments/background/seitenstand/modell.cjs');

const python = process.argv[2];
const packageLab = path.resolve('experiments/page-lab/abhaengigkeiten');

function runPython(args, expectedExit) {
  const result = spawnSync(python, ['-B', ...args], {encoding:'utf8', timeout:10000, windowsHide:true,
    env:{...process.env,PYTHONIOENCODING:'utf-8'}});
  assert.ifError(result.error);
  assert.equal(result.status,expectedExit,result.stderr);
  return result.stdout;
}

async function verifyMcp(good,incomplete) {
  const transport = new StdioClientTransport({command:process.execPath,
    args:['mcp.cjs','--fachmodule-simulation'],env:{FX_TP_PYTHON:python},stderr:'pipe'});
  const client = new Client({name:'fx-fachmodule-vergleich',version:'1.0.0'});
  let errors = 0;
  transport.stderr.on('data',()=>errors++);
  client.onerror = ()=>errors++;
  await client.connect(transport,{timeout:5000});
  async function call(name,args={}) {
    const result = await client.callTool({name,arguments:args},{timeout:15000});
    const data = result.structuredContent;
    assert.ok(data);
    assert.equal(data.mode,'fachmodule-simulation');
    assert.equal(data.source,'simulation');
    assert.equal(Boolean(result.isError),Boolean(data.error));
    return data;
  }
  try {
    const expectedTools = ['get_capabilities','get_page_state','get_status','get_tool_status',
      'run_connection_test','validate_page_package'];
    assert.deepEqual((await client.listTools()).tools.map(tool=>tool.name).sort(),expectedTools);
    assert.deepEqual((await call('get_capabilities')).tools.map(tool=>tool.name).sort(),expectedTools);

    const initial = await call('get_tool_status',{tool:'validate_page_package'});
    assert.equal(initial.assessment.connection,'untested');
    assert.equal(initial.evidence,null);
    assert.deepEqual((await call('validate_page_package',{scenario:'matching'})).report,good);
    assert.deepEqual((await call('validate_page_package',{scenario:'missing'})).report,incomplete);
    assert.equal((await call('get_page_state',{scenario:'startup'})).state.editor,'unknown');
    assert.equal((await call('get_tool_status',{tool:'get_page_state'})).evidence,null);

    assert.equal((await call('get_status')).paired,true);
    const paired = await call('get_tool_status',{tool:'get_page_state'});
    assert.equal(paired.assessment.connection,'paired');
    assert.equal(paired.evidence.tool,'get_status');
    assert.equal((await call('get_page_state',{scenario:'disconnected'})).state.connection,'disconnected');
    assert.equal((await call('validate_page_package',{scenario:'invalid-raster'})).error,'invalid-package');
    assert.deepEqual((await call('get_tool_status',{tool:'get_page_state'})).evidence,paired.evidence);
    assert.equal((await call('run_connection_test')).roundtrip,'passed');
    assert.equal((await call('get_tool_status',{tool:'run_connection_test'})).assessment.connection,'roundtrip-passed');
    assert.equal((await call('validate_page_package',{scenario:'matching',path:'arbitrary'})).error,'invalid-input');
  } finally {
    await client.close();
    assert.equal(errors,0);
  }
}

async function verify() {
  fs.mkdirSync(path.resolve('.build'),{recursive:true});
  const directory = fs.mkdtempSync(path.resolve('.build/fachmodule-'));
  try {
    runPython(['-c', 'import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); from beispiele import create; create(Path(sys.argv[2]))',packageLab,directory],0);
    const checker = path.join(packageLab,'pruefen.py');
    const pages = path.join(directory,'seiten.tpz2');
    const expected = path.join(packageLab,'soll.json');
    const good = JSON.parse(runPython([checker,pages,'--tpe',path.join(directory,'passend.tpe'),'--soll',expected],0));
    const incomplete = JSON.parse(runPython([checker,pages,'--soll',expected],1));
    assert.equal(good.status,'passend');
    assert.equal(good.seiten.length,2);
    assert.equal(incomplete.status,'fehlend');

    const server = await connect();
    try {
      const catalog = await server.call('get_capabilities');
      const evidence = {tool:'get_status',response:await server.call('get_status')};
      assert.equal(catalog.mode,'simulation');
      assert.equal(evaluateTool(catalog,'get_status',evidence).connection,'paired');
      assert.equal(evaluateTool(catalog,'get_status',{...evidence,response:{...evidence.response,valid:'false'}}).connection,'unknown');
      assert.equal(evaluateTool(catalog,'create_page').availability,'missing');

      const pageModel = createModel();
      const session = pageModel.start();
      assert.equal(session.receive({type:'info',currentPagePathMainDevice:good.seiten[0],
        currentPagePathSecondaryDevices:[{tpDeviceId:'synthetic-a',currentPagePath:'\\probe\\A.tml'}]}),true);
      // Das Paketlabor und das Nachrichtenmodell verwenden bewusst getrennte Testseiten.
      const initial = pageModel.read();
      assert.equal(initial.info.main.infoPath.validity,'unknown');
      assert.equal(initial.editor,'unknown');
      assert.equal(initial.display,'unknown');
      assert.equal(session.receive({type:'broadcast',event:'pageChange',deviceId:'synthetic-a',
        previousPageName:'A',pageName:'B'}),true);
      assert.equal(pageModel.read().latestChange.association.role,'secondary-1');
      assert.equal(pageModel.read().info.secondary.devices[0].infoPath.validity,'superseded');
      session.disconnect();
      assert.equal(pageModel.read().info,null);
      assert.equal(pageModel.read().connection,'disconnected');
      assert.equal(evaluateTool(catalog,'get_status',evidence).connection,'paired');
      assert.equal(good.status,'passend');
    } finally { await server.close(); }
    await verifyMcp(good,incomplete);
    return {packet:'passed',connection:'passed',pageMessages:'passed',boundaries:'passed',mcp:'passed'};
  } finally { fs.rmSync(directory,{recursive:true,force:true}); }
}

verify().then(result=>console.log(JSON.stringify(result))).catch(error=>{
  console.error(error);
  process.exitCode = 1;
});
