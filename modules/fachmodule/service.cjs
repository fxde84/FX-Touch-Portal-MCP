'use strict';

const {z} = require('zod');
const {version} = require('../../package.json');
const {catalog} = require('../../packages/protocol/capabilities.cjs');
const {evaluateTool} = require('../connection/tool-status.cjs');
const simulation = require('../../simulation/service.cjs');
const windows = require('../../experiments/background/seitenstand/mcp.cjs');
const pages = require('../../experiments/page-lab/abhaengigkeiten/mcp.cjs');

const source = 'simulation';
const mode = 'fachmodule-simulation';
const probes = new Set(['get_status','run_connection_test']);
const probeErrors = new Set(['busy','timeout','stale-ticket','invalid-state','bridge-offline',
  'cancelled','unsupported','invalid-input','permission-denied']);
const empty = z.strictObject({});
const statusInput = z.strictObject({tool:z.string().regex(/^[A-Za-z0-9_]{1,64}$/)});
const statusTool = {
  name:'get_tool_status',
  description:'Werkzeugangebot und letzte beobachtete synthetische Verbindungsprobe dieser Sitzung auswerten.',
  inputSchema:z.toJSONSchema(statusInput),
  annotations:{readOnlyHint:true,openWorldHint:false}
};

const definitions = new Map([
  ...simulation.tools.filter(tool => probes.has(tool.name)).map(tool => [tool.name,{tool,input:empty}]),
  [statusTool.name,{tool:statusTool,input:statusInput}],
  ...[windows,pages].map(adapter => [adapter.tool.name,{
    ...adapter,input:z.strictObject({scenario:z.enum(adapter.tool.inputSchema.properties.scenario.enum)})
  }])
]);

const bodyError = error => ({valid:false,error});
const respond = data => ({...data,source,mode,receivedAt:new Date().toISOString()});
const fail = error => respond(bodyError(error));

function probeBody(response) {
  if (response?.source !== source) return bodyError('invalid-state');
  if (response.valid === false && probeErrors.has(response.error)) return response;
  if (response.mode !== 'simulation' || response.version !== version || response.error !== undefined ||
      (Object.hasOwn(response,'valid') && response.valid !== true) ||
      typeof response.paired !== 'boolean' || !['untested','passed','failed'].includes(response.roundtrip)) {
    return bodyError('invalid-state');
  }
  return {...response,valid:true};
}

function createService(inspect, open = simulation.createService) {
  const end = new AbortController();
  let backend, pending, evidence;

  async function observe(name,signal) {
    let body;
    try {
      backend ??= await open('--simulation','ok');
      signal.throwIfAborted();
      body = probeBody(await backend.call(name,{},signal));
    } catch {
      body = bodyError('bridge-offline');
    }
    if (signal.aborted) body = {...body,...bodyError('cancelled')};
    const response = respond({...body,version});
    evidence = {tool:name,response};
    return response;
  }

  async function execute(name,definition,args,signal) {
    if (probes.has(name)) return observe(name,signal);
    if (name === statusTool.name) {
      return respond({valid:true,assessment:evaluateTool(inspect({}),args.tool,evidence),
        evidence:evidence ? {tool:evidence.tool,receivedAt:evidence.response.receivedAt} : null});
    }
    try {
      const result = await definition.call(args,signal);
      return signal.aborted ? fail('cancelled') : respond(result);
    } catch {
      return fail(signal.aborted ? 'cancelled' : 'invalid-state');
    }
  }

  async function call(name,args,abort) {
    const definition = definitions.get(name);
    if (!definition) return fail('permission-denied');
    const input = definition.input.safeParse(args);
    if (!input.success) return fail('invalid-input');
    const signal = abort ? AbortSignal.any([end.signal,abort]) : end.signal;
    if (signal.aborted) return fail('cancelled');
    if (pending) return fail('busy');
    pending = execute(name,definition,input.data,signal);
    try {
      return await pending;
    } finally {
      pending = undefined;
    }
  }

  async function close() {
    end.abort();
    await pending;
    if (backend) {
      const service = backend;
      backend = undefined;
      await service.close();
    }
    evidence = undefined;
  }
  return {call,close};
}

function createMode() {
  const inventory = catalog(mode,source,[...definitions.values()].map(entry=>entry.tool));
  // Auch eine ungültige Katalogabfrage trägt den Modus im gemeinsamen Antwortumschlag.
  const inspect = args => ({mode,...inventory.inspect(args)});
  return {source,tools:inventory.tools,inspect,createService:()=>createService(inspect)};
}

module.exports = {createMode,createService};
