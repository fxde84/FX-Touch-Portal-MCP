'use strict';

const {z} = require('zod');
const {version} = require('../../package.json');
const {id} = require('../../apps/touch-portal-plugin/fxtest/core.cjs');
const {localHealthClient} = require('../../packages/bridge/client.cjs');
const {createHostService,hostTools,source,policy} = require('./service.cjs');
const {catalog} = require('../../packages/protocol/capabilities.cjs');
const {evaluateTool} = require('./tool-status.cjs');

const mode = 'verbindungsstatus-live';
const statusInput = z.strictObject({series:z.number().int().positive().optional()});
const toolInput = z.strictObject({tool:z.string().regex(/^[A-Za-z0-9_]{1,64}$/)});
const statusTool = {...hostTools.find(tool=>tool.name==='get_status'),inputSchema:z.toJSONSchema(statusInput)};
const toolStatus = {
  name:'get_tool_status',
  description:'Werkzeugangebot und letzte beobachtete Kopplungsabfrage dieser Sitzung auswerten.',
  inputSchema:z.toJSONSchema(toolInput),
  annotations:{readOnlyHint:true,openWorldHint:false}
};

// Nur die festgelegten Antwortfelder des r002-Hostdienstes übernehmen.
const hostReply = z.strictObject({source:z.literal(source),mode:z.literal('host-rundlauf'),
  revision:z.literal('host-r002'),series:z.number().int().positive(),receivedAt:z.iso.datetime()});
const statusFields = {
  component:z.literal(id),version:z.literal(version),manifest:z.literal(2),api:z.literal(10),
  sequence:z.number().int().min(1).max(policy.calls),roundtrip:z.literal('untested'),
  target:z.literal('untested'),tablet:z.literal('untested')
};
const observedReply = z.union([
  hostReply.extend({...statusFields,valid:z.literal(true),paired:z.literal(true)}),
  hostReply.extend({...statusFields,valid:z.literal(false),paired:z.literal(false),
    error:z.enum(['busy','timeout','stale-ticket','invalid-state','bridge-offline','cancelled'])})
]);
const retry = z.number().int().min(0).max(policy.lifetimeMs);
const rejectedReply = z.union([
  hostReply.extend({valid:z.literal(false),error:z.enum(['busy','cancelled','invalid-input','invalid-series','permission-denied'])}),
  hostReply.extend({valid:z.literal(false),error:z.literal('rate-limit'),retryAfterMs:retry}),
  hostReply.extend({valid:z.literal(false),error:z.literal('limit'),nextSeries:z.number().int().positive(),retryAfterMs:retry})
]);

const respond = (body,receivedAt=new Date().toISOString()) => ({...body,source,mode,version,receivedAt});
const fail = error => respond({valid:false,error});

async function createService(inspect,open,now) {
  const end = new AbortController();
  const backend = await createHostService(binding=>{
    const query = open(binding);
    return (name,signal)=>{
      if (name!=='health') throw Error('profile');
      return query('health',signal);
    };
  },now);
  let pending, evidence;

  async function observe(args,signal) {
    let response, observed = true;
    try {
      const raw = await backend.call('get_status',args,signal);
      const read = observedReply.safeParse(raw);
      if (read.success) {
        response = respond(read.data,read.data.receivedAt);
      } else {
        const rejected = rejectedReply.safeParse(raw);
        if (rejected.success) {
          response = respond(rejected.data,rejected.data.receivedAt);
          observed = false;
        } else {
          backend.close();
          response = fail('invalid-state');
        }
      }
    } catch {
      backend.close();
      response = fail('invalid-state');
    }
    if (signal.aborted && response.error!=='cancelled') response = fail('cancelled');
    if (observed) evidence = {tool:'get_status',response};
    return response;
  }

  async function call(name,args,abort) {
    if (name!=='get_status' && name!=='get_tool_status') return fail('permission-denied');
    const input = (name==='get_status'?statusInput:toolInput).safeParse(args);
    if (!input.success) return fail('invalid-input');
    const signal = abort ? AbortSignal.any([end.signal,abort]) : end.signal;
    if (signal.aborted) return fail('cancelled');
    if (pending) return fail('busy');
    if (name==='get_tool_status') {
      return respond({valid:true,assessment:evaluateTool(inspect({}),input.data.tool,evidence),
        currentConnection:'unknown',
        evidence:evidence ? {tool:evidence.tool,receivedAt:evidence.response.receivedAt,scope:'historical'} : null});
    }
    pending = observe(input.data,signal);
    try { return await pending; }
    finally { pending = undefined; }
  }

  async function close() {
    end.abort();
    backend.close();
    await pending;
    evidence = undefined;
  }
  return {call,close};
}

function createMode(open=localHealthClient,now=()=>performance.now()) {
  const inventory = catalog(mode,source,[statusTool,toolStatus]);
  const inspect = args => ({mode,...inventory.inspect(args)});
  return {source,tools:inventory.tools,inspect,createService:()=>createService(inspect,open,now)};
}

module.exports = {createMode};
