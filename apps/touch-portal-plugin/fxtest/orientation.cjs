'use strict';

const source = 'touch-portal-event';
const profile = 'device.orientation';
const ttlMs = 3000;
const actionId = 'de.fxde84.fxtest.orientation.observe';
const instanceId = actionId + '.instance';
const orientationId = actionId + '.orientation';

function validName(value) {
  return typeof value === 'string' && value.length > 0 && value.length <= 128 &&
    value.trim() === value && !/[\p{Cc}\p{Cs}]/u.test(value) && !value.includes('${');
}

function createObserver(now = () => performance.now()) {
  const aliases = new Map();
  const states = new Map();

  function reset() {
    aliases.clear();
    states.clear();
  }

  function assign(phone, tablet) {
    reset();
    if (!validName(phone) || !validName(tablet) || phone.normalize() === tablet.normalize()) {
      return false;
    }
    aliases.set(phone, 'phone');
    aliases.set(tablet, 'tablet');
    return true;
  }

  function observe(message) {
    const {data} = message;
    if (message.type !== 'action' || message.actionId !== actionId ||
        message.pluginId !== 'de.fxde84.fxtest' || Object.keys(message).length !== 4 ||
        !Array.isArray(data) || data.length !== 2) return;
    if (!data.every(field => field && Object.keys(field).length === 2 &&
        Object.hasOwn(field, 'value') && Object.hasOwn(field, 'id'))) return;
    const instance = data.find(field => field.id === instanceId);
    const orientation = data.find(field => field.id === orientationId);
    const device = aliases.get(instance?.value);
    if (!device || !orientation) return;

    let screen = 'unknown';
    if (orientation.value === '1') screen = 'portrait';
    if (orientation.value === '2') screen = 'landscape';
    const seq = (states.get(device)?.seq ?? 0) + 1;
    states.set(device, {screen, seq, time:now()});
  }

  function read(device) {
    const state = states.get(device);
    let reason = null;
    if (!aliases.size) reason = 'unassigned';
    else if (!state) reason = 'missing';
    else if (now() - state.time > ttlMs) reason = 'expired';
    else if (state.screen === 'unknown') reason = 'unknown';
    return {source, profile, device, valid:!reason, reason,
      screen:reason ? 'unknown' : state.screen, seq:state?.seq ?? null};
  }
  return {assign, observe, read, reset};
}

module.exports = {source, profile, actionId, instanceId, orientationId, ttlMs, createObserver};
