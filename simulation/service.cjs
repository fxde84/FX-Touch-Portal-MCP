'use strict';
const {z} = require('zod');
const {simulate} = require('./simulation.cjs');
const {profiles,id} = require('../apps/touch-portal-plugin/fxtest/core.cjs');
const {descriptions,readable,cases,direct,normalize} = require('./registry.cjs');
const {reports,limits} = require('./reports.cjs');
const {version} = require('../package.json');

const definitions = {
  get_status: ['Simulierte Kopplung lesen.',z.strictObject({})],
  run_connection_test: ['Rundlauf ausschließlich simulieren.',z.strictObject({})],
  list_profiles: ['Erlaubte Leseprofile, Grenzen und Testfälle anzeigen.',z.strictObject({})],
  get_states: ['Genau ein simuliertes Leseprofil abfragen.',z.strictObject({profile:z.enum(readable)})],
  run_test: ['Einen festen Offline-Test ausführen.',z.strictObject({testId:z.enum([...cases.keys()])})],
  get_test_report: ['Einen kurzlebigen Bericht dieses Prozesses lesen.',z.strictObject({reportId:z.uuidv4()})]
};
const tools = Object.entries(definitions).map(([name,[description,schema]]) => ({
  name, description, inputSchema:z.toJSONSchema(schema),
  annotations:{readOnlyHint:!['run_connection_test','run_test'].includes(name),destructiveHint:false,openWorldHint:false}
}));

function validate(name,args) {
  if (typeof name !== 'string' || !Object.hasOwn(definitions,name)) return 'permission-denied';
  if (definitions[name][1].safeParse(args).success) return;
  if (name === 'get_states' && typeof args?.profile === 'string') {
    if (Object.hasOwn(profiles,args.profile) && profiles[args.profile].change) return 'permission-denied';
    if (!readable.includes(args.profile)) return 'unknown-profile';
  }
  return 'invalid-input';
}

const errors = new Set(['busy','timeout','stale-ticket','invalid-state','bridge-offline','cancelled','unsupported']);
class Failure extends Error {
  constructor(code) { super(errors.has(code) ? code : 'invalid-state'); }
}
const codeOf = (e,signal) => signal.aborted ? 'cancelled' : e instanceof Failure ? e.message : 'bridge-offline';

async function createService(mode,fault,now) {
  if (mode !== '--simulation') throw Error('mode');
  const sim = await simulate(fault);
  const store = reports(now), end = new AbortController();
  let active = false;
  function close() {
    end.abort();
    store.clear();
    sim.close();
  }
  async function call(name,args,abort) {
    const signal = abort ? AbortSignal.any([end.signal,abort]) : end.signal;
    const respond = data => ({source:'simulation',receivedAt:new Date().toISOString(),...data});
    const fail = error => respond({error,valid:false});
    const denied = validate(name,args);
    if (denied) return fail(denied);
    if (signal.aborted) return fail('cancelled');
    if (name === 'list_profiles') return respond({
      profiles:descriptions, tests:[...cases.keys()], limits:{...limits,bridgeTimeoutMs:350,parallel:1}
    });
    if (name === 'get_test_report') {
      const report = store.get(args.reportId);
      return report ? respond({report}) : fail('report-not-found');
    }
    if (active) return fail('busy');
    active = true;
    async function read(profile,sample) {
      signal.throwIfAborted();
      const state = direct.has(profile) ? direct.get(profile)(sample) : await sim.read(profile,signal,sample);
      signal.throwIfAborted();
      if (state.error) throw new Failure(state.error);
      return normalize.has(profile) ? normalize.get(profile)(state) : state;
    }
    try {
      if (name === 'get_status' || name === 'run_connection_test') {
        const status = {mode:'simulation',component:id,version,revision:'r004',manifest:2,api:10,
          paired:false,roundtrip:'untested',target:'untested',installation:'untested',tablet:'untested'};
        try {
          status.paired = (await read('health')).paired === true;
          if (name === 'run_connection_test') status.roundtrip = (await read('ping')).reply ? 'passed' : 'failed';
          return respond(status);
        } catch (e) {
          if (status.paired) status.roundtrip = 'failed';
          return {...fail(codeOf(e,signal)),...status};
        }
      }
      if (name === 'get_states') {
        const state = await read(args.profile);
        return respond({valid:state.valid !== false,via:direct.has(args.profile) ? 'direct' : 'touch-portal',state});
      }
      const entry = cases.get(args.testId);
      const start = performance.now();
      let result;
      try {
        result = await entry.run((profile,sample) => {
          if (!entry.profiles.includes(profile) || !readable.includes(profile)) throw new Failure('invalid-state');
          return read(profile,sample);
        },signal);
      } catch (e) {
        result = {outcome:'unknown',firstDeviation:codeOf(e,signal),checks:{complete:false}};
      }
      signal.throwIfAborted();
      const report = store.save({testId:args.testId,source:'simulation',profiles:entry.profiles,
        createdAt:new Date().toISOString(),durationMs:Math.round(performance.now()-start),...result});
      const error = result.outcome === 'passed' ? null :
        errors.has(result.firstDeviation) ? result.firstDeviation : result.outcome;
      return respond(error ? {report,error} : {report});
    } catch (e) {
      return fail(codeOf(e,signal));
    } finally { active = false; }
  }
  return {call,close,get calls(){return sim.calls;}};
}
module.exports = {createService,tools};
