'use strict';

const {createModel} = require('./modell.cjs');

const scenarios = [
  'before-info', 'startup', 'assigned-change', 'unassigned-change', 'disconnected', 'reconnected'
];

const tool = {
  name: 'get_page_state',
  description: 'Gemeldete Seitenpfade, Seitenwechsel und Gerätezuordnung in einem festen synthetischen Szenario lesen.',
  inputSchema: {
    type: 'object',
    properties: {scenario: {type: 'string', enum: [...scenarios]}},
    required: ['scenario'],
    additionalProperties: false
  },
  annotations: {readOnlyHint: true, openWorldHint: false}
};

const first = 'synthetic-device-a';
const second = 'synthetic-device-b';

function populatedInfo() {
  return {
    type: 'info', sdkVersion: 10, currentPagePathMainDevice: '\\(main).tml',
    currentPagePathSecondaryDevices: [
      {tpDeviceId: first, currentPagePath: '\\probe\\A.tml'},
      {tpDeviceId: second, currentPagePath: '\\andere\\A.tml'}
    ]
  };
}

function assignedChange() {
  return {type: 'broadcast', event: 'pageChange', previousPageName: 'A', pageName: 'B', deviceId: first};
}

function call(args, signal) {
  if (signal?.aborted) return {valid: false, error: 'cancelled'};
  if (args === null || typeof args !== 'object' || Array.isArray(args) ||
      Reflect.ownKeys(args).length !== 1 || !Object.hasOwn(args, 'scenario') ||
      !scenarios.includes(args.scenario)) {
    return {valid: false, error: 'invalid-input'};
  }

  const {scenario} = args;
  const model = createModel();
  const connection = model.start();

  if (scenario === 'before-info') {
    connection.receive(assignedChange());
  } else if (scenario === 'startup') {
    connection.receive({type: 'info', sdkVersion: 10, currentPagePathMainDevice: '', currentPagePathSecondaryDevices: []});
  } else {
    connection.receive(populatedInfo());
    if (scenario === 'unassigned-change') {
      connection.receive({type: 'broadcast', event: 'pageChange', previousPageName: 'A', pageName: 'B'});
    } else {
      connection.receive(assignedChange());
    }

    if (scenario === 'disconnected' || scenario === 'reconnected') connection.disconnect();
    if (scenario === 'reconnected') {
      const fresh = model.start();
      fresh.receive({
        type: 'info', sdkVersion: 10, currentPagePathMainDevice: '',
        currentPagePathSecondaryDevices: [{tpDeviceId: first, currentPagePath: '\\probe\\B.tml'}]
      });
      connection.receive(assignedChange());
      connection.receive({type: 'closePlugin'});
    }
  }

  return {valid: true, scenario, state: model.read()};
}

module.exports = {tool, call};
