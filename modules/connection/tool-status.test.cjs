'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const {version} = require('../../package.json');
const {catalog} = require('../../packages/protocol/capabilities.cjs');
const {tools,hostTools,source,createService,createHostService} = require('./service.cjs');
const {tools:simulationTools} = require('../../simulation/service.cjs');
const {evaluateTool} = require('./tool-status.cjs');

// Originale Katalogerzeugung, ausschließlich synthetische Antworten auf Werkzeugaufrufe.
const live = catalog('live-rundlauf',source,tools).inspect({});
const host = catalog('host-rundlauf',source,hostTools).inspect({});
const simulation = catalog('simulation','simulation',simulationTools).inspect({});
const failure = (catalog,error,fields={}) => ({source:catalog.source,valid:false,error,...fields});
const status = (catalog,fields) => ({
  source:catalog.source, mode:catalog.mode, version:catalog.version,
  paired:false, roundtrip:'untested', ...fields
});
const expected = (catalog,tool,fields={}) => ({
  tool, source:catalog.source, mode:catalog.mode, version,
  availability:'present', access:'unknown', connection:'untested', reason:null, ...fields
});
const unknown = tool => ({tool,source:null,mode:null,version:null,
  availability:'unknown',access:'unknown',connection:'unknown',reason:null});

for (const info of [live,host,simulation]) {
  test(`K01 · Werkzeug im Katalog, Verbindung ungeprüft · ${info.mode}`, () => {
    assert.deepEqual(evaluateTool(info,'get_status'),expected(info,'get_status'));
  });
}

test('K01 · gültiger Katalog ohne gesuchtes Werkzeug', () => {
  assert.deepEqual(evaluateTool(live,'get_states'),
    expected(live,'get_states',{availability:'missing'}));
  assert.deepEqual(evaluateTool(simulation,'get_states'),expected(simulation,'get_states'));
});

test('K01 · ausdrücklich verweigertes Werkzeug trotz Angebot', () => {
  const evidence = {tool:'get_states',response:failure(simulation,'permission-denied')};
  assert.deepEqual(evaluateTool(simulation,'get_states',evidence),
    expected(simulation,'get_states',{access:'denied',reason:'permission-denied'}));
});

test('K01 · fehlendes Werkzeug und explizite Verweigerung gleichzeitig', () => {
  const evidence = {tool:'get_states',response:failure(host,'permission-denied')};
  assert.deepEqual(evaluateTool(host,'get_states',evidence),
    expected(host,'get_states',{availability:'missing',access:'denied',reason:'permission-denied'}));
});

test('K01 · nachgewiesener Brückenfehler aus Statusantwort', () => {
  const evidence = {tool:'get_status',response:status(live,failure(live,'bridge-offline'))};
  assert.deepEqual(evaluateTool(live,'run_connection_test',evidence),
    expected(live,'run_connection_test',{connection:'failed',reason:'bridge-offline'}));
});

test('K01 · Brückenfehler auch bei Diensterzeugung ohne Statusfelder', () => {
  const evidence = {tool:'get_states',response:failure(simulation,'bridge-offline')};
  assert.deepEqual(evaluateTool(simulation,'get_states',evidence),
    expected(simulation,'get_states',{connection:'failed',reason:'bridge-offline'}));
});

test('K01 · Zeitüberschreitung der ausgeführten Verbindungsprobe', () => {
  const response = status(host,failure(host,'timeout',{paired:true,roundtrip:'failed'}));
  assert.deepEqual(evaluateTool(host,'run_connection_test',{tool:'run_connection_test',response}),
    expected(host,'run_connection_test',{connection:'failed',reason:'timeout'}));
});

test('K01 · bestätigte Kopplung ohne bestätigten Rundlauf', () => {
  const response = status(live,{paired:true,valid:true});
  assert.deepEqual(evaluateTool(live,'get_status',{tool:'get_status',response}),
    expected(live,'get_status',{connection:'paired'}));
});

test('K01 · bestätigter simulierter Rundlauf bleibt als Simulation sichtbar', () => {
  const response = status(simulation,{paired:true,roundtrip:'passed'});
  assert.deepEqual(evaluateTool(simulation,'run_connection_test',{tool:'run_connection_test',response}),
    expected(simulation,'run_connection_test',{connection:'roundtrip-passed'}));
});

test('K01 · ausdrücklich fehlgeschlagener Rundlauf ohne gesonderten Fehlercode', () => {
  const response = status(simulation,{paired:true,roundtrip:'failed'});
  assert.deepEqual(evaluateTool(simulation,'run_connection_test',{tool:'run_connection_test',response}),
    expected(simulation,'run_connection_test',{connection:'failed',reason:'roundtrip-failed'}));
});

const probeResults = [
  ['get_status','untested','paired',null],
  ['run_connection_test','passed','roundtrip-passed',null],
  ['run_connection_test','failed','failed','roundtrip-failed']
];

for (const info of [live,host,simulation]) {
  test(`K01 · fehlerhafte vorhandene Gültigkeitsmarker · ${info.mode}`, () => {
    for (const valid of ['false','true',null,0,1,{},[],undefined]) {
      for (const [tool,roundtrip] of probeResults) {
        const response = status(info,{paired:true,roundtrip,valid});
        assert.deepEqual(evaluateTool(info,tool,{tool,response}),
          expected(info,tool,{connection:'unknown'}),`${tool} / ${roundtrip} / ${String(valid)}`);
      }
    }
  });

  test(`K01 · fehlender Gültigkeitsmarker gemäß Modus · ${info.mode}`, () => {
    for (const [tool,roundtrip,connection,reason] of probeResults) {
      const response = status(info,{paired:true,roundtrip});
      const fields = info.mode === 'simulation' ? {connection,reason} : {connection:'unknown'};
      assert.deepEqual(evaluateTool(info,tool,{tool,response}),expected(info,tool,fields));
    }
  });

  test(`K01 · boolesche Gültigkeitsmarker · ${info.mode}`, () => {
    for (const [tool,roundtrip,connection,reason] of probeResults) {
      for (const valid of [true,false]) {
        const response = status(info,{paired:true,roundtrip,valid});
        const fields = valid ? {connection,reason} : {connection:'unknown'};
        assert.deepEqual(evaluateTool(info,tool,{tool,response}),expected(info,tool,fields));
      }
    }
  });
}

for (const [info,build] of [[live,createService],[host,createHostService]]) {
  test(`K01 · Originaldienst mit künstlicher Gegenstelle · ${info.mode}`, async () => {
    for (const [tool,connection] of [['get_status','paired'],['run_connection_test','roundtrip-passed']]) {
      const calls = [];
      const service = await build(() => async name => {
        calls.push(name);
        return name === 'health' ? {paired:true} : {name:'ping',reply:true,values:{}};
      },() => 0);
      try {
        const response = await service.call(tool,{});
        assert.equal(response.valid,true);
        assert.deepEqual(calls,tool === 'get_status' ? ['health'] : ['health','ping']);
        assert.deepEqual(evaluateTool(info,tool,{tool,response}),expected(info,tool,{connection}));
      } finally {
        service.close();
      }
    }
  });
}

for (const error of ['busy','rate-limit','limit','cancelled','invalid-input','invalid-state',
  'stale-ticket','unsupported','unknown-profile','timeout','unrecognized']) {
  test(`K01 · Fehler ohne belegten Verbindungsfehler · ${error}`, () => {
    const evidence = {tool:'get_status',response:failure(live,error)};
    assert.deepEqual(evaluateTool(live,'get_status',evidence),
      expected(live,'get_status',{connection:'unknown'}));
  });
}

test('K01 · fehlende oder fehlerhafte Katalogantwort beweist kein fehlendes Werkzeug', () => {
  for (const info of [undefined,null,{},catalog('live-rundlauf',source,tools).inspect({extra:true}),
    {...live,tools:[]},{...live,tools:[...live.tools,live.tools[0]]},
    {...live,tools:[...live.tools,{name:'get_states'}]}, {...live,version:undefined},
    {...live,connection:'failed'}, {...live,server:'other-server'}]) {
    assert.deepEqual(evaluateTool(info,'get_states'),unknown('get_states'));
  }
});

test('K01 · fremde Antworten werden nicht der betrachteten Sitzung zugeordnet', () => {
  for (const response of [failure(simulation,'bridge-offline'),
    status(host,failure(host,'bridge-offline')),
    status(live,failure(live,'bridge-offline',{version:'9.0.0'})),
    {valid:false,error:'bridge-offline'}, undefined]) {
    assert.deepEqual(evaluateTool(live,'get_status',{tool:'get_status',response}),
      expected(live,'get_status',{connection:'unknown'}));
  }
});

test('K01 · Verweigerung bezieht sich nur auf das tatsächlich aufgerufene Werkzeug', () => {
  const evidence = {tool:'get_status',response:failure(live,'permission-denied')};
  assert.deepEqual(evaluateTool(live,'run_connection_test',evidence),
    expected(live,'run_connection_test'));
});

test('K01 · fremder Werkzeugfehler darf keinen Verbindungsfehler auslösen', () => {
  const evidence = {tool:'get_states',response:failure(simulation,'bridge-offline')};
  assert.deepEqual(evaluateTool(simulation,'run_test',evidence),
    expected(simulation,'run_test',{connection:'unknown'}));
});

test('K01 · freie Fehlermeldung und widersprüchlicher Erfolgsmarker sind keine Evidenz', () => {
  for (const response of [{source:source,message:'bridge-offline'},
    {source:source,valid:true,error:'bridge-offline'},
    status(live,{paired:false,valid:true})]) {
    assert.deepEqual(evaluateTool(live,'get_status',{tool:'get_status',response}),
      expected(live,'get_status',{connection:'unknown'}));
  }
});
