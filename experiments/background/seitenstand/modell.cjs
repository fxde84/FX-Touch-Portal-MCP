'use strict';

// Feste, ausschließlich synthetische Testseiten. Namen und Pfade sind verschiedene Felder.
const paths = new Set(['\\(main).tml', '\\probe\\A.tml', '\\probe\\B.tml', '\\andere\\A.tml']);
const names = new Set(['(main)', 'A', 'B']);
const maxSecondaryDevices = 8;

function field(value, allowed, source, validity) {
  if (allowed.has(value)) return {value, source, validity};
  let reason = 'outside-test-pages';
  if (value === undefined || value === null || value === '') reason = 'missing';
  else if (typeof value !== 'string') reason = 'invalid';
  return {value: null, source, validity: 'unknown', reason};
}

function deviceId(value) {
  if (typeof value !== 'string' || value.length < 1 || value.length > 128 ||
      value.trim() !== value || /[\x00-\x1f\x7f]/.test(value)) return null;
  return value;
}

function object(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function slot(role, association, path, source) {
  return {
    role,
    association,
    infoPath: field(path, paths, source, 'last-info-report'),
    lastAssignedChange: null
  };
}

function empty(connection) {
  return {connection, info: null, latestChange: null, editor: 'unknown', display: 'unknown'};
}

function createModel() {
  let state = empty('disconnected');
  let active = null;
  let ids = [];

  function reset(connection) {
    ids = [];
    state = empty(connection);
  }

  function readInfo(message) {
    const main = slot('main', 'id-not-reported-in-info', message.currentPagePathMainDevice,
      'info.currentPagePathMainDevice');
    const entries = message.currentPagePathSecondaryDevices;
    let secondary = {status: 'missing', devices: []};
    if (Array.isArray(entries) && entries.length <= maxSecondaryDevices && entries.every(object)) {
      ids = entries.map(entry => deviceId(entry.tpDeviceId));
      const devices = entries.map((entry, index) => {
        const id = ids[index];
        let association = 'unique-id-in-info';
        if (id === null) association = 'id-missing-or-invalid';
        else if (ids.filter(value => value === id).length !== 1) association = 'duplicate-id';
        return slot(`secondary-${index + 1}`, association, entry.currentPagePath,
          'info.currentPagePathSecondaryDevices[].currentPagePath');
      });
      secondary = {status: entries.length ? 'reported-list' : 'reported-empty', devices};
    } else if (entries !== undefined && entries !== null) {
      secondary = {status: 'invalid-or-over-limit', devices: []};
    }
    state.connection = 'paired';
    state.info = {main, secondary};
  }

  function associate(message) {
    const id = deviceId(message.deviceId);
    if (id === null) return {status: 'missing-or-invalid-id', role: null};
    const matches = ids.filter(value => value === id).length;
    if (matches > 1) return {status: 'duplicate-id', role: null};
    if (matches === 0) return {status: 'no-secondary-match', role: null};
    if (ids.includes(null)) return {status: 'incomplete-secondary-ids', role: null};
    return {status: 'matched-secondary-id', role: `secondary-${ids.indexOf(id) + 1}`};
  }

  function readChange(message) {
    const association = associate(message);
    const change = {
      source: 'broadcast.pageChange', validity: 'received-in-connection', association,
      previousName: field(message.previousPageName, names, 'broadcast.previousPageName', 'reported'),
      pageName: field(message.pageName, names, 'broadcast.pageName', 'reported')
    };
    state.latestChange = change;
    const slots = [state.info.main, ...state.info.secondary.devices];
    for (const device of slots) {
      if (device.role === association.role) {
        if (device.infoPath.value !== null) device.infoPath.validity = 'superseded';
        device.lastAssignedChange = {...change, validity: 'latest-assigned-report'};
      } else if (association.role === null) {
        // Ein nicht zuordenbarer Wechsel kann jedes bekannte Gerät betreffen.
        if (device.infoPath.validity === 'last-info-report') device.infoPath.validity = 'uncertain';
        if (device.lastAssignedChange) device.lastAssignedChange.validity = 'uncertain';
      }
    }
  }

  function start() {
    // Ein Handler gilt nur für die Verbindung, bei der er erzeugt wurde.
    const session = {};
    active = session;
    reset('awaiting-info');

    function disconnect() {
      if (active !== session) return false;
      active = null;
      reset('disconnected');
      return true;
    }

    function receive(message) {
      if (active !== session || !object(message)) return false;
      if (message.type === 'closePlugin') return disconnect();
      if (message.type === 'info') {
        if (state.connection !== 'awaiting-info' ||
            (message.status !== undefined && message.status !== 'paired')) {
          disconnect();
          return false;
        }
        readInfo(message);
        return true;
      }
      if (state.connection !== 'paired' || message.type !== 'broadcast' || message.event !== 'pageChange') {
        return false;
      }
      readChange(message);
      return true;
    }

    return {receive, disconnect};
  }

  return {start, read: () => structuredClone(state)};
}

module.exports = {createModel};
