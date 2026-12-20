'use strict';

const assert = require('node:assert/strict');
const {test} = require('node:test');
const {createModel} = require('./modell.cjs');

const main = '\\(main).tml';
const a = '\\probe\\A.tml';
const b = '\\probe\\B.tml';
const otherA = '\\andere\\A.tml';
const first = 'synthetic-device-a';
const second = 'synthetic-device-b';

function info(overrides = {}) {
  return {
    type: 'info', sdkVersion: 10, currentPagePathMainDevice: main,
    currentPagePathSecondaryDevices: [
      {tpDeviceId: first, currentPagePath: a, deviceName: 'Synthetic'},
      {tpDeviceId: second, currentPagePath: otherA, deviceName: 'Synthetic'}
    ], ...overrides
  };
}

function change(overrides = {}) {
  return {type: 'broadcast', event: 'pageChange', previousPageName: 'A', pageName: 'B', deviceId: first,
    ...overrides};
}

function paired(message = info()) {
  const model = createModel();
  const connection = model.start();
  assert.equal(connection.receive(message), true);
  return {model, connection};
}

function checkDisconnected(model) {
  assert.deepEqual(model.read(), {
    connection: 'disconnected', info: null, latestChange: null, editor: 'unknown', display: 'unknown'
  });
}

test('Start vor info: keine Seitenangaben, frueher Broadcast wird verworfen', () => {
  const model = createModel();
  checkDisconnected(model);
  const connection = model.start();
  assert.equal(connection.receive(change()), false);
  assert.equal(model.read().connection, 'awaiting-info');
  assert.equal(model.read().info, null);
  assert.equal(model.read().latestChange, null);
});

test('Start mit leeren info-Pfaden und leerer Liste', () => {
  const {model, connection} = paired(info({currentPagePathMainDevice: '', currentPagePathSecondaryDevices: []}));
  const {connection: status, info: data, latestChange} = model.read();
  assert.equal(status, 'paired');
  assert.deepEqual(data.main.infoPath, {
    value: null, source: 'info.currentPagePathMainDevice', validity: 'unknown', reason: 'missing'
  });
  assert.deepEqual(data.secondary, {status: 'reported-empty', devices: []});
  assert.equal(latestChange, null);
  assert.equal(connection.receive(change()), true);
  assert.equal(model.read().latestChange.association.status, 'no-secondary-match');
  assert.equal(model.read().info.main.infoPath.validity, 'unknown');
});

test('info liefert getrennte Pfade und Sekundaerrollen, keine Hauptgeraete-ID', () => {
  const {model} = paired();
  const view = model.read();
  assert.equal(view.info.main.association, 'id-not-reported-in-info');
  assert.equal(view.info.main.infoPath.value, main);
  assert.equal(view.info.main.infoPath.validity, 'last-info-report');
  assert.equal(view.info.secondary.status, 'reported-list');
  assert.deepEqual(view.info.secondary.devices.map(device => [device.role, device.association, device.infoPath]), [
    ['secondary-1', 'unique-id-in-info', {value: a,
      source: 'info.currentPagePathSecondaryDevices[].currentPagePath', validity: 'last-info-report'}],
    ['secondary-2', 'unique-id-in-info', {value: otherA,
      source: 'info.currentPagePathSecondaryDevices[].currentPagePath', validity: 'last-info-report'}]
  ]);
  assert.equal(view.latestChange, null);
  assert.equal(view.editor, 'unknown');
  assert.equal(view.display, 'unknown');
  assert.doesNotMatch(JSON.stringify(view), /synthetic-device-|Synthetic/);
});

test('Fehlende info-Felder sind unbekannt, ein leeres Array bleibt unterscheidbar', () => {
  const {model} = paired({type: 'info'});
  assert.deepEqual(model.read().info.secondary, {status: 'missing', devices: []});
  assert.equal(model.read().info.main.infoPath.reason, 'missing');
  const invalid = paired(info({currentPagePathMainDevice: 10, currentPagePathSecondaryDevices: {}})).model;
  assert.equal(invalid.read().info.main.infoPath.reason, 'invalid');
  assert.equal(invalid.read().info.secondary.status, 'invalid-or-over-limit');
});

test('Eindeutiger Wechsel betrifft eine Sekundaerrolle, Name bleibt vom Pfad getrennt', () => {
  const {model, connection} = paired();
  assert.equal(connection.receive(change()), true);
  const view = model.read();
  const [changed, untouched] = view.info.secondary.devices;
  assert.deepEqual(view.latestChange, {
    source: 'broadcast.pageChange', validity: 'received-in-connection',
    association: {status: 'matched-secondary-id', role: 'secondary-1'},
    previousName: {value: 'A', source: 'broadcast.previousPageName', validity: 'reported'},
    pageName: {value: 'B', source: 'broadcast.pageName', validity: 'reported'}
  });
  assert.equal(changed.infoPath.value, a);
  assert.equal(changed.infoPath.validity, 'superseded');
  assert.deepEqual(changed.lastAssignedChange, {...view.latestChange, validity: 'latest-assigned-report'});
  assert.equal(untouched.infoPath.value, otherA);
  assert.equal(untouched.infoPath.validity, 'last-info-report');
  assert.equal(untouched.lastAssignedChange, null);
  assert.equal(view.info.main.infoPath.validity, 'last-info-report');
  assert.equal(view.editor, 'unknown');
  assert.equal(view.display, 'unknown');
});

test('Zwei getrennte Wechsel behalten je Rolle die letzte zugeordnete Meldung', () => {
  const {model, connection} = paired();
  connection.receive(change());
  connection.receive(change({deviceId: second, pageName: '(main)'}));
  const view = model.read();
  assert.equal(view.latestChange.association.role, 'secondary-2');
  assert.deepEqual(view.info.secondary.devices.map(device => device.lastAssignedChange.pageName.value), ['B', '(main)']);
  connection.receive(change({previousPageName: 'B', pageName: 'A'}));
  assert.deepEqual(model.read().info.secondary.devices.map(device => device.lastAssignedChange.pageName.value), ['A', '(main)']);
});

test('Wechsel mit ID, aber ohne Seitenname oder Vorgaenger', () => {
  const {model, connection} = paired();
  connection.receive({type: 'broadcast', event: 'pageChange', deviceId: first});
  const {info: data, latestChange} = model.read();
  assert.equal(latestChange.association.role, 'secondary-1');
  assert.equal(latestChange.pageName.reason, 'missing');
  assert.equal(latestChange.previousName.reason, 'missing');
  assert.equal(data.secondary.devices[0].infoPath.validity, 'superseded');
  assert.equal(data.secondary.devices[0].lastAssignedChange.pageName.value, null);
});

test('Fehlende ID: weder Name noch IP wird als Ersatzzuordnung benutzt', () => {
  const {model, connection} = paired();
  connection.receive(change());
  const unassigned = {type: 'broadcast', event: 'pageChange', pageName: 'A', deviceName: 'Synthetic', deviceIp: '192.0.2.1'};
  connection.receive(unassigned);
  const view = model.read();
  assert.deepEqual(view.latestChange.association, {status: 'missing-or-invalid-id', role: null});
  assert.equal(view.latestChange.pageName.value, 'A');
  assert.equal(view.info.main.infoPath.validity, 'uncertain');
  assert.equal(view.info.secondary.devices[1].infoPath.validity, 'uncertain');
  assert.equal(view.info.secondary.devices[0].lastAssignedChange.validity, 'uncertain');
  assert.doesNotMatch(JSON.stringify(view), /192\.0\.2\.1|Synthetic/);
  connection.receive(change({pageName: 'A'}));
  assert.equal(model.read().info.secondary.devices[0].lastAssignedChange.validity, 'latest-assigned-report');
  assert.equal(model.read().info.secondary.devices[1].infoPath.validity, 'uncertain');
});

test('Unbekannte ID wird auch bei passendem Namen nicht zum Hauptgeraet', () => {
  const {model, connection} = paired();
  connection.receive(change({deviceId: 'synthetic-unlisted', previousPageName: '(main)'}));
  const view = model.read();
  assert.deepEqual(view.latestChange.association, {status: 'no-secondary-match', role: null});
  assert.equal(view.info.main.lastAssignedChange, null);
  assert.equal(view.info.main.infoPath.validity, 'uncertain');
});

test('Doppelte Sekundaer-IDs erlauben keine Zuordnung', () => {
  const {model, connection} = paired(info({currentPagePathSecondaryDevices: [
    {tpDeviceId: first, currentPagePath: a}, {tpDeviceId: first, currentPagePath: b}
  ]}));
  connection.receive(change());
  const data = model.read();
  assert.deepEqual(data.info.secondary.devices.map(device => device.association), ['duplicate-id', 'duplicate-id']);
  assert.deepEqual(data.latestChange.association, {status: 'duplicate-id', role: null});
  assert.ok(data.info.secondary.devices.every(device => device.lastAssignedChange === null));
});

test('Unvollstaendige ID-Liste: vorhandener Pfad und unklare Zuordnung bleiben sichtbar', () => {
  const {model, connection} = paired(info({currentPagePathSecondaryDevices: [
    {tpDeviceId: first, currentPagePath: a}, {tpDeviceId: '', currentPagePath: b}
  ]}));
  connection.receive(change());
  assert.deepEqual(model.read().latestChange.association, {status: 'incomplete-secondary-ids', role: null});
  const secondDevice = model.read().info.secondary.devices[1];
  assert.equal(secondDevice.association, 'id-missing-or-invalid');
  assert.equal(secondDevice.infoPath.value, b);
  assert.equal(secondDevice.infoPath.validity, 'uncertain');
});

test('Fehlerhafte oder zu grosse Listen liefern keine scheinbaren Zuordnungen', () => {
  for (const entries of [[{tpDeviceId: first}, null], Array.from({length: 9}, () => ({tpDeviceId: first}))]) {
    const {model, connection} = paired(info({currentPagePathSecondaryDevices: entries}));
    connection.receive(change());
    assert.deepEqual(model.read().info.secondary, {status: 'invalid-or-over-limit', devices: []});
    assert.equal(model.read().latestChange.association.status, 'no-secondary-match');
  }
});

test('Fremde Testwerte und Zusatzfelder werden weder als Pfad noch als Name ausgegeben', () => {
  const {model, connection} = paired(info({currentPagePathMainDevice: '\\unlisted\\A.tml',
    settings: [{example: 'SYNTHETIC_IGNORED'}]}));
  connection.receive(change({pageName: 'SYNTHETIC_IGNORED', previousPageName: 42, deviceId: 7}));
  const view = model.read();
  assert.equal(view.info.main.infoPath.reason, 'outside-test-pages');
  assert.equal(view.latestChange.pageName.reason, 'outside-test-pages');
  assert.equal(view.latestChange.previousName.reason, 'invalid');
  assert.equal(view.latestChange.association.status, 'missing-or-invalid-id');
  assert.doesNotMatch(JSON.stringify(view), /SYNTHETIC_IGNORED|unlisted/);
});

test('Andere Nachrichtentypen veraendern das Modell nicht', () => {
  const {model, connection} = paired();
  const view = model.read();
  for (const message of [null, [], {type: 'action'}, {type: 'broadcast', event: 'other'}, {type: 'pageChange'}]) {
    assert.equal(connection.receive(message), false);
  }
  assert.deepEqual(model.read(), view);
});

test('Verbindungsabbruch und closePlugin loeschen alle Meldungen', () => {
  for (const stop of [c => c.disconnect(), c => c.receive({type: 'closePlugin'})]) {
    const {model, connection} = paired();
    connection.receive(change());
    assert.equal(stop(connection), true);
    checkDisconnected(model);
    assert.equal(connection.receive(change()), false);
    assert.equal(connection.receive(info()), false);
    assert.equal(connection.disconnect(), false);
    checkDisconnected(model);
  }
});

test('Neue Verbindung beginnt leer; verspaetete Handler der alten Verbindung wirken nicht', () => {
  const {model, connection: old} = paired();
  old.receive(change());
  const fresh = model.start();
  assert.equal(old.receive(info()), false);
  assert.equal(old.disconnect(), false);
  assert.equal(fresh.receive(change()), false);
  assert.equal(model.read().info, null);
  fresh.receive(info({currentPagePathMainDevice: '', currentPagePathSecondaryDevices: [
    {tpDeviceId: first, currentPagePath: b}
  ]}));
  assert.equal(old.receive(change()), false);
  assert.equal(old.receive({type: 'closePlugin'}), false);
  const view = model.read();
  assert.equal(view.connection, 'paired');
  assert.equal(view.info.main.infoPath.validity, 'unknown');
  assert.equal(view.info.secondary.devices[0].infoPath.value, b);
  assert.equal(view.info.secondary.devices[0].lastAssignedChange, null);
  assert.equal(view.latestChange, null);
});

test('Abgelehntes oder wiederholtes info beendet die Modellverbindung', () => {
  const model = createModel();
  const rejected = model.start();
  assert.equal(rejected.receive(info({status: 'refused'})), false);
  checkDisconnected(model);
  const connection = model.start();
  assert.equal(connection.receive(info({status: 'paired'})), true);
  connection.receive(change());
  assert.equal(connection.receive(info()), false);
  checkDisconnected(model);
});

test('Ein ausgegebener Stand ist eine unabhaengige Momentaufnahme', () => {
  const {model, connection} = paired();
  const result = model.read();
  result.info.main.infoPath.value = 'changed-copy';
  assert.equal(model.read().info.main.infoPath.value, main);
  connection.disconnect();
  checkDisconnected(model);
});
