'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {spawnSync} = require('node:child_process');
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

async function verify() {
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
      return {packet:'passed',connection:'passed',pageMessages:'passed',boundaries:'passed'};
    } finally { await server.close(); }
  } finally { fs.rmSync(directory,{recursive:true,force:true}); }
}

verify().then(result=>console.log(JSON.stringify(result))).catch(error=>{
  console.error(error);
  process.exitCode = 1;
});
