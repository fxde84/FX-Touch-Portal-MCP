'use strict';

const assert = require('node:assert/strict');
const {test} = require('node:test');
const childProcess = require('node:child_process');
const {existsSync} = require('node:fs');
const path = require('node:path');
const {performance} = require('node:perf_hooks');
const {tool, call} = require('./mcp.cjs');

const realSpawn = childProcess.spawn;
const interpreter = process.env.FX_TP_PYTHON || 'python';
const scenarios = ['matching', 'missing', 'foreign', 'unknown', 'invalid-raster'];
const failure = error => ({valid: false, error});

function track(t, replacement = realSpawn) {
  const records = [];
  t.mock.method(childProcess, 'spawn', (file, args, options) => {
    const record = {file, args, options, closed: false};
    records.push(record);
    const child = replacement(file, args, options);
    record.child = child;
    child.once('close', () => { record.closed = true; });
    return child;
  });
  return records;
}

function clean(records) {
  for (const record of records) {
    if (record.child) assert.equal(record.closed, true);
    assert.equal(existsSync(record.options.cwd), false);
  }
}

function pythonCode(code, options, args = []) {
  return realSpawn(interpreter, ['-I', '-B', '-c', code, ...args], options);
}

test('Descriptor und alle fünf festen Python-Prüffälle', async t => {
  const records = track(t);
  assert.equal(tool.name, 'validate_page_package');
  assert.deepEqual(tool.inputSchema, {
    type: 'object', properties: {scenario: {type: 'string', enum: scenarios}},
    required: ['scenario'], additionalProperties: false
  });
  assert.deepEqual(tool.annotations, {readOnlyHint: true, destructiveHint: false, openWorldHint: false});

  const results = [];
  for (const scenario of scenarios) results.push(await call({scenario}));
  for (const [index, status] of ['passend', 'fehlend', 'fremd', 'unbekannt'].entries()) {
    const result = results[index];
    assert.equal(result.valid, true);
    assert.equal(result.scenario, scenarios[index]);
    assert.equal(result.report.status, status);
    assert.deepEqual(result.report.seiten, ['\\FX S01 Hoch.tml', '\\FX S01 Quer.tml']);
    assert.equal(result.report.werte.length, 9);
  }
  assert.deepEqual(results[0].report.abweichungen, []);
  assert.deepEqual(results[1].report.abweichungen, ['Ereignis fehlt: FX S01 Drehung je Instanz']);
  assert.ok(results[2].report.abweichungen.some(entry => entry.includes('Orientation 2 Seitenziel')));
  assert.ok(results[3].report.hinweis.includes('Keine Sollvorgabe'));
  assert.deepEqual(results[4], failure('invalid-package'));

  // Ein späterer Aufruf darf weder alte Dateien noch ein geändertes Ergebnis übernehmen.
  results[0].report.seiten.pop();
  assert.equal((await call({scenario: 'matching'})).report.seiten.length, 2);
  assert.equal(records.length, 6);
  assert.equal(new Set(records.map(record => record.options.cwd)).size, records.length);
  for (const [index, record] of records.entries()) {
    assert.equal(record.file, interpreter);
    assert.deepEqual(record.args, ['-I', '-B', path.join(__dirname, 'mcp_szenario.py'),
      index < scenarios.length ? scenarios[index] : 'matching']);
    assert.equal(record.options.shell, false);
    assert.equal(record.options.windowsHide, true);
    assert.deepEqual(record.options.stdio, ['ignore', 'pipe', 'pipe']);
  }
  clean(records);
});

test('Strikte Eingabe und bereits abgebrochenes Signal starten kein Kind', async t => {
  const records = track(t);
  for (const args of [
    undefined, null, [], {}, 'matching', {scenario: true}, {scenario: ['matching']},
    {scenario: 'Matching'}, {scenario: 'matching '}, {scenario: '../seiten.tpz2'},
    {scenario: 'matching', path: 'PRIVATE_PATH'}, {scenario: 'matching', interpreter: 'PRIVATE_EXE'},
    {scenario: 'matching', env: {FX_TP_PYTHON: 'PRIVATE_EXE'}},
    Object.create({scenario: 'matching'}), {get scenario() { throw Error('getter'); }}
  ]) {
    assert.deepEqual(await call(args), failure('invalid-input'));
  }
  const controller = new AbortController();
  controller.abort('PRIVATE_REASON');
  assert.deepEqual(await call({scenario: 'matching'}, controller.signal), failure('cancelled'));
  assert.equal(records.length, 0);
});

test('Abbruch eines gestarteten Kindes, paralleler Aufruf und anschließende Freigabe',
  {timeout: 15_000}, async t => {
    const controller = new AbortController();
    let ready;
    const started = new Promise(resolve => { ready = resolve; });
    const records = track(t, (file, args, options) => {
      const child = pythonCode(
        'from pathlib import Path; import time; Path("marker").write_text("synthetic"); print("ready", flush=True); time.sleep(60)',
        options);
      child.stdout.once('data', ready);
      return child;
    });
    const pending = call({scenario: 'matching'}, controller.signal);
    await started;
    assert.equal(existsSync(path.join(records[0].options.cwd, 'marker')), true);
    assert.deepEqual(await call({scenario: 'missing'}), failure('busy'));
    controller.abort('PRIVATE_REASON');
    assert.deepEqual(await pending, failure('cancelled'));
    clean(records);
    t.mock.restoreAll();
    assert.equal((await call({scenario: 'matching'})).report.status, 'passend');
  });

test('Zeitgrenze beendet das schlafende Python-Kind und bereinigt seine Dateien',
  {timeout: 15_000}, async t => {
    const records = track(t, (file, args, options) =>
      pythonCode('from pathlib import Path; import time; Path("marker").touch(); time.sleep(60)', options));
    const start = performance.now();
    assert.deepEqual(await call({scenario: 'matching'}), failure('timeout'));
    const elapsed = performance.now() - start;
    assert.ok(elapsed >= 9_500 && elapsed < 14_000, 'Zeitgrenze: ' + elapsed);
    assert.equal(records.length, 1);
    clean(records);
  });

test('Begrenzte Ausgabe auf stdout und stderr beendet das Kind', {timeout: 15_000}, async t => {
  const streams = ['stdout', 'stderr'];
  const records = track(t, (file, args, options) => {
    const stream = streams.shift();
    return pythonCode('import sys,time; stream=sys.' + stream +
      '; stream.write("X"*32768); stream.flush(); time.sleep(60)', options);
  });
  for (let index = 0; index < 2; index++) {
    const start = performance.now();
    assert.deepEqual(await call({scenario: 'matching'}), failure('limit'));
    assert.ok(performance.now() - start < 10_000);
  }
  assert.equal(records.length, 2);
  clean(records);
});

test('Bereinigte Prozess-, JSON- und Ausgabefehler', async t => {
  const actual = await call({scenario: 'matching'});
  assert.equal(actual.valid, true);
  const privateReport = structuredClone(actual);
  privateReport.report.abweichungen.push('PRIVATE_PATH: D:\\private\\file');
  const inputs = [
    ['import sys; print("PRIVATE_STDERR", file=sys.stderr); sys.exit(7)', []],
    ['print("PRIVATE_RAW_OUTPUT")', []],
    ['import sys; print(sys.argv[1])', [JSON.stringify({...actual, raw: 'PRIVATE_PATH'})]],
    ['import sys; print(sys.argv[1])', [JSON.stringify(privateReport)]],
    ['import sys; print(sys.argv[1]); print("PRIVATE_STDERR", file=sys.stderr)', [JSON.stringify(actual)]],
    ['import sys; print(sys.argv[1])', [JSON.stringify(failure('invalid-package'))]]
  ];
  const count = inputs.length;
  const records = track(t, (file, args, options) => {
    const [code, inputsForChild] = inputs.shift();
    return pythonCode(code, options, inputsForChild);
  });
  for (let index = 0; index < count; index++) {
    const result = await call({scenario: 'matching'});
    assert.deepEqual(result, failure('package-check-failed'));
    assert.ok(!JSON.stringify(result).includes('PRIVATE_'));
  }
  assert.equal(records.length, count);
  clean(records);
});

test('Fehlender Interpreter, Standardwert und synchroner Startfehler', async t => {
  const initial = process.env.FX_TP_PYTHON;
  t.after(() => {
    if (initial === undefined) delete process.env.FX_TP_PYTHON;
    else process.env.FX_TP_PYTHON = initial;
  });
  process.env.FX_TP_PYTHON = path.join(__dirname, 'fehlender-s02-interpreter.exe');
  assert.equal(existsSync(process.env.FX_TP_PYTHON), false);
  const records = track(t);
  assert.deepEqual(await call({scenario: 'matching'}), failure('package-check-failed'));
  clean(records);
  t.mock.restoreAll();

  delete process.env.FX_TP_PYTHON;
  const unavailable = track(t, () => { throw Error('PRIVATE_START_ERROR'); });
  assert.deepEqual(await call({scenario: 'matching'}), failure('package-check-failed'));
  assert.equal(unavailable[0].file, 'python');
  clean(unavailable);
});
