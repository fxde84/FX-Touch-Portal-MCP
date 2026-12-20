'use strict';

const assert = require('node:assert/strict');
const {test} = require('node:test');
const {tool, call} = require('./mcp.cjs');

const scenarios = ['before-info', 'startup', 'assigned-change', 'unassigned-change', 'disconnected', 'reconnected'];

function stateFor(scenario) {
  const result = call({scenario});
  assert.deepEqual(Object.keys(result).sort(), ['scenario', 'state', 'valid']);
  assert.equal(result.valid, true);
  assert.equal(result.scenario, scenario);
  assert.equal(result.state.editor, 'unknown');
  assert.equal(result.state.display, 'unknown');
  assert.doesNotMatch(JSON.stringify(result), /synthetic-device-|tpDeviceId|deviceId|deviceIp|deviceName/);
  return result.state;
}

test('Descriptor erlaubt ausschließlich das feste Szenario und markiert das Werkzeug lesend', () => {
  assert.equal(tool.name, 'get_page_state');
  assert.ok(tool.description.length > 0);
  assert.deepEqual(tool.inputSchema, {
    type: 'object', properties: {scenario: {type: 'string', enum: scenarios}},
    required: ['scenario'], additionalProperties: false
  });
  assert.equal(tool.annotations.readOnlyHint, true);
  assert.equal(tool.annotations.openWorldHint, false);
});

test('before-info verwirft den verfrühten Wechsel', () => {
  assert.deepEqual(stateFor('before-info'), {
    connection: 'awaiting-info', info: null, latestChange: null, editor: 'unknown', display: 'unknown'
  });
});

test('startup zeigt die leeren Seitenfelder der Startantwort', () => {
  const state = stateFor('startup');
  assert.equal(state.connection, 'paired');
  assert.deepEqual(state.info.main.infoPath, {
    value: null, source: 'info.currentPagePathMainDevice', validity: 'unknown', reason: 'missing'
  });
  assert.equal(state.info.main.association, 'id-not-reported-in-info');
  assert.deepEqual(state.info.secondary, {status: 'reported-empty', devices: []});
  assert.equal(state.latestChange, null);
});

test('assigned-change ordnet nur der passenden Sekundärrolle einen Seitennamen zu', () => {
  const state = stateFor('assigned-change');
  assert.equal(state.connection, 'paired');
  assert.equal(state.info.main.infoPath.validity, 'last-info-report');
  const [changed, untouched] = state.info.secondary.devices;
  assert.deepEqual(state.latestChange, {
    source: 'broadcast.pageChange', validity: 'received-in-connection',
    association: {status: 'matched-secondary-id', role: 'secondary-1'},
    previousName: {value: 'A', source: 'broadcast.previousPageName', validity: 'reported'},
    pageName: {value: 'B', source: 'broadcast.pageName', validity: 'reported'}
  });
  assert.equal(changed.infoPath.value, '\\probe\\A.tml');
  assert.equal(changed.infoPath.validity, 'superseded');
  assert.deepEqual(changed.lastAssignedChange, {...state.latestChange, validity: 'latest-assigned-report'});
  assert.equal(untouched.infoPath.value, '\\andere\\A.tml');
  assert.equal(untouched.infoPath.validity, 'last-info-report');
  assert.equal(untouched.lastAssignedChange, null);
});

test('unassigned-change markiert sämtliche möglichen Rollen als unsicher', () => {
  const state = stateFor('unassigned-change');
  assert.equal(state.connection, 'paired');
  assert.deepEqual(state.latestChange.association, {status: 'missing-or-invalid-id', role: null});
  assert.equal(state.latestChange.pageName.value, 'B');
  assert.equal(state.latestChange.pageName.source, 'broadcast.pageName');
  for (const device of [state.info.main, ...state.info.secondary.devices]) {
    assert.equal(device.infoPath.validity, 'uncertain');
    assert.equal(device.lastAssignedChange, null);
  }
});

test('disconnected liefert keine alten Seiten- oder Wechselangaben', () => {
  assert.deepEqual(stateFor('disconnected'), {
    connection: 'disconnected', info: null, latestChange: null, editor: 'unknown', display: 'unknown'
  });
});

test('reconnected enthält ausschließlich die neue Kopplungsantwort', () => {
  const state = stateFor('reconnected');
  assert.equal(state.connection, 'paired');
  assert.equal(state.info.main.infoPath.validity, 'unknown');
  assert.equal(state.latestChange, null);
  assert.equal(state.info.secondary.status, 'reported-list');
  assert.deepEqual(state.info.secondary.devices, [{
    role: 'secondary-1', association: 'unique-id-in-info',
    infoPath: {value: '\\probe\\B.tml', source: 'info.currentPagePathSecondaryDevices[].currentPagePath',
      validity: 'last-info-report'}, lastAssignedChange: null
  }]);
});

test('Ungültige Eingaben und freie Zusatzfelder werden mit festem Fehler abgewiesen', () => {
  const invalid = [undefined, null, '', true, 0, [], ['startup'], {}, {scenario: null},
    {scenario: 1}, {scenario: ['startup']}, {scenario: {}}, {scenario: 'STARTUP'}, {scenario: ''},
    {scenario: 'unknown'}, {scenario: 'startup '}, {scenario: 'constructor'},
    {scenario: 'startup', path: 'example'}, {scenario: 'startup', deviceId: 'example'},
    Object.create({scenario: 'startup'}), {scenario: 'startup', [Symbol('extra')]: true}];
  for (const args of invalid) {
    assert.deepEqual(call(args), {valid: false, error: 'invalid-input'});
  }
});

test('Bereits abgebrochenes Signal liefert nur den festen Abbruchfehler', () => {
  const controller = new AbortController();
  controller.abort(new Error('synthetic ignored reason'));
  for (const scenario of scenarios) {
    assert.deepEqual(call({scenario}, controller.signal), {valid: false, error: 'cancelled'});
  }
  assert.deepEqual(call({}, controller.signal), {valid: false, error: 'cancelled'});
  assert.equal(call({scenario: 'startup'}, new AbortController().signal).valid, true);
});

test('Aufrufe und ausgegebene Zustände sind voneinander unabhängig', () => {
  const baseline = scenarios.map(stateFor);
  const changed = stateFor('assigned-change');
  changed.info.secondary.devices[0].infoPath.value = 'changed-copy';
  changed.latestChange.association.role = 'changed-copy';
  stateFor('disconnected');
  stateFor('reconnected');
  for (let index = scenarios.length - 1; index >= 0; index--) {
    assert.deepEqual(stateFor(scenarios[index]), baseline[index]);
  }
});
