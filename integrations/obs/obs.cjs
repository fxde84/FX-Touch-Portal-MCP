'use strict';
// Reiner Protokolladapter. Keine Verbindung, Anmeldung oder Zieladresse.
const {z} = require('zod');
const paired = require('./obs-compare.cjs');
const profile = 'obs.stream.status';
const fields = {[profile]:{outputActive:'boolean',outputReconnecting:'boolean'}};
const outputs = 1 << 6;
const version = z.object({
  obsVersion:z.string().regex(/^\d{1,3}\.\d{1,3}\.\d{1,3}$/),
  obsWebSocketVersion:z.string().regex(/^5\.\d{1,3}\.\d{1,3}$/),
  rpcVersion:z.literal(1),
  availableRequests:z.array(z.string().max(100)).max(512)
});
const status = z.object({outputActive:z.boolean(),outputReconnecting:z.boolean()});
const event = z.object({op:z.literal(5),d:z.object({
  eventType:z.literal('StreamStateChanged'),eventIntent:z.literal(outputs),
  eventData:z.object({outputActive:z.boolean(),outputState:z.enum([
    'OBS_WEBSOCKET_OUTPUT_STARTED','OBS_WEBSOCKET_OUTPUT_STOPPED',
    'OBS_WEBSOCKET_OUTPUT_RECONNECTING','OBS_WEBSOCKET_OUTPUT_RECONNECTED'
  ])})
})});
function response(packet,requestType,requestId,schema) {
  const d = packet?.d;
  if (packet?.op !== 7 || d?.requestType !== requestType || d.requestId !== requestId ||
      d.requestStatus?.result !== true || d.requestStatus.code !== 100) return;
  return schema.safeParse(d.responseData).data;
}

function snapshot(exchange) {
  function get(requestType,requestId,schema) {
    const packet = exchange({op:6,d:{requestType,requestId}});
    return response(packet,requestType,requestId,schema);
  }
  const info = get('GetVersion','version',version);
  if (!info || Number(info.obsVersion.split('.')[0]) < 28 ||
      !info.availableRequests.includes('GetStreamStatus')) return {error:'unsupported'};
  const values = get('GetStreamStatus','status',status);
  if (!values) return {error:'invalid-state'};
  return {name:profile,reply:true,values};
}
function decodeEvent(packet) {
  return event.safeParse(packet).data?.d.eventData;
}

// Synthetische op-7-Antworten. Nicht benötigte Felder dürfen nie im Bericht landen.
function fixture(active=false,unavailable=false,reconnecting=false) {
  return ({d:{requestType,requestId}}) => {
    const responseData = requestType === 'GetVersion'
      ? {obsVersion:'33.0.3',obsWebSocketVersion:'5.7.0',rpcVersion:1,
          availableRequests:unavailable ? [] : ['GetVersion','GetStreamStatus']}
      : {outputActive:active,outputReconnecting:reconnecting,outputTimecode:'PRIVATE_MARKER'};
    return {op:7,d:{requestType,requestId,requestStatus:{result:true,code:100},responseData}};
  };
}
const direct = {[profile]:(sample)=>snapshot(fixture(sample?.active,sample?.unavailable,sample?.reconnecting))};
const cases = {
  O01:{
    profiles:[profile],
    async run(read) {
      const initial = await read(profile);
      const change = decodeEvent({op:5,d:{eventType:'StreamStateChanged',eventIntent:outputs,
        eventData:{outputActive:true,outputState:'OBS_WEBSOCKET_OUTPUT_STARTED'}}});
      const final = await read(profile,{active:true});
      const checks = {initial:initial.values.outputActive === false,
        event:change?.outputActive === true && change.outputState === 'OBS_WEBSOCKET_OUTPUT_STARTED',
        final:final.values.outputActive === change?.outputActive && !final.values.outputReconnecting};
      const firstDeviation = Object.keys(checks).find(key=>!checks[key]) ?? null;
      return {outcome:firstDeviation ? 'mismatch':'passed',checks,firstDeviation,independent:false,
        observations:[initial.values,change,final.values]};
    }
  },
  O02:{
    profiles:[profile],
    async run(read) {
      await read(profile,{unavailable:true});
      return {outcome:'mismatch',firstDeviation:'capability-not-checked',checks:{capability:false}};
    }
  }
};
module.exports = {version:'2',fields:{...fields,...paired.fields},direct,
  cases:{...cases,...paired.cases},extra:paired.extra,fixtures:paired.fixtures,
  normalize:paired.normalize,decodeEvent,snapshot,fixture};
