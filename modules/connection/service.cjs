'use strict';
// MCP-L01 · nur der lokale r002-Rundlauf. Der Transport legt den Modus beim Start fest.
const {z} = require('zod');
const {isDeepStrictEqual:same} = require('node:util');
const {id} = require('../../apps/touch-portal-plugin/fxtest/core.cjs');
const {localClient} = require('../../packages/bridge/client.cjs');
const {version} = require('../../package.json');

const policy = Object.freeze({calls:5, pauseMs:5000, callMs:6500, lifetimeMs:60000});
const schema = z.strictObject({});
const hostSchema = schema.extend({series:z.number().int().positive().optional()});
function connectionTools(input, hint='') {
  return [
    ['get_status','Lokale r002-Kopplung lesen.',true],
    ['run_connection_test','Einmal das Ereignis FX Rundlauf in Touch Portal auslösen.',false]
  ].map(([name,description,readOnlyHint])=>({
    name, description:description+hint, inputSchema:z.toJSONSchema(input),
    annotations:{readOnlyHint,destructiveHint:false,openWorldHint:false}
  }));
}
const tools = connectionTools(schema);
const hostTools = connectionTools(hostSchema,
  ' series beginnt bei 1. Höchstens fünf Aufrufe je 60 s, mindestens fünf Sekunden Pause.');
const source = 'r002';
const known = new Set(['busy','timeout','stale-ticket','invalid-state','bridge-offline','cancelled']);

function createService(open=localClient, now=()=>performance.now()) {
  return build(open,now,false);
}
function createHostService(open=localClient, now=()=>performance.now()) {
  return build(open,now,true);
}
async function build(open,now,host) {
  const end = new AbortController();
  let expires = host ? null : now()+policy.lifetimeMs;
  let query, active=false, calls=0, next=-Infinity;
  let release, series=1;
  const binding=host?{}:undefined, recent=[];
  function close() { clearTimeout(release); end.abort(); query=undefined; }
  async function call(name,args,abort) {
    const respond = data => ({source,mode:host?'host-rundlauf':'live-rundlauf',
      revision:host?'host-r002':'mcp-live-r001',...(host?{series}:{}),
      receivedAt:new Date().toISOString(),...data});
    const dispatch = name==='run_connection_test' ? {dispatch:'not-sent'} : {};
    const fail = (error,status) => respond({...dispatch,...status,valid:false,error});
    if (name!=='get_status' && name!=='run_connection_test') return fail('permission-denied');
    const input = (host?hostSchema:schema).safeParse(args);
    if (!input.success) return fail('invalid-input');
    if (abort?.aborted || end.signal.aborted) return fail('cancelled');
    if (active) return fail('busy');
    const at=now();
    if (host) {
      // Eine abgelaufene Reihe nie mit einem verspäteten Aufruf wieder öffnen.
      const requested=input.data.series??1;
      const expired=expires!==null && at>=expires;
      const following=expires!==null && requested===series+1;
      if (requested!==series && !following) return fail('invalid-series');
      if (!following && (expired || calls>=policy.calls))
        return fail('limit',{nextSeries:series+1,retryAfterMs:Math.ceil(Math.max(0,expires-at,next-at))});
      while (recent.length && recent[0]+policy.lifetimeMs<=at) recent.shift();
      const capacity=recent.length>=policy.calls ? recent[0]+policy.lifetimeMs : -Infinity;
      const ready=Math.max(next,capacity,following?expires:-Infinity);
      if (at<ready) return fail('rate-limit',{retryAfterMs:Math.ceil(ready-at)});
      if (following || expires===null) {
        clearTimeout(release);
        query=undefined;
        series=requested;
        calls=0;
        expires=at+policy.lifetimeMs;
        release=setTimeout(()=>{query=undefined;},policy.lifetimeMs);
        release.unref();
      }
      recent.push(at);
    } else {
      if (at>=expires || calls>=policy.calls) return fail('limit');
      if (at<next) return fail('rate-limit');
    }

    active=true;
    const timeout=AbortSignal.timeout(Math.min(policy.callMs,Math.max(1,Math.ceil(expires-now()))));
    const signal=AbortSignal.any([end.signal,timeout,...(abort?[abort]:[])]);
    const status={component:id,version,manifest:2,api:10,sequence:++calls,
      paired:false,roundtrip:'untested',target:'untested',tablet:'untested'};
    function stop(error) {
      // Nach einem unklaren Ausgang keine weitere Abfrage in dieser Sitzung.
      close();
      return fail(error,status);
    }
    function failure(value) {
      return known.has(value?.error) ? value.error : 'invalid-state';
    }
    try {
      query ??= open(binding);
      signal.throwIfAborted();
      const health=await query('health',signal);
      signal.throwIfAborted();
      if (now()>=expires) return stop('timeout');
      if (!same(health,{paired:true})) return stop(failure(health));
      status.paired=true;
      if (name==='run_connection_test') {
        status.roundtrip='failed';
        // Ältere Adapter kennen die Schreibgrenze nicht. Ab Aufruf bleibt die Wirkung offen.
        let beforeWrite;
        if (query.tracksWrite) beforeWrite=()=>{status.dispatch='unknown';};
        else status.dispatch='unknown';
        const ping=await query('ping',signal,beforeWrite);
        signal.throwIfAborted();
        if (now()>=expires) return stop('timeout');
        // r002 antwortet mit busy, bevor es das Ereignis auslöst.
        if (same(ping,{error:'busy'})) status.dispatch='not-sent';
        if (!same(ping,{name:'ping',reply:true,values:{}})) return stop(failure(ping));
        status.dispatch='confirmed';
        status.roundtrip='passed';
      }
      return respond({...status,valid:true});
    } catch {
      return stop(timeout.aborted?'timeout':signal.aborted?'cancelled':'bridge-offline');
    } finally {
      next=now()+policy.pauseMs;
      if (calls>=policy.calls) query=undefined;
      active=false;
    }
  }
  return {call,close};
}
module.exports={tools,hostTools,createService,createHostService,source,policy};
