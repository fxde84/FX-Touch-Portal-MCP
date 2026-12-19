'use strict';
const {z} = require('zod');
const {cases} = require('../../simulation/registry.cjs');
const offline = require('../../simulation/service.cjs');

const source = 'simulation';
const jobId = z.uuidv4();
const testId = z.enum([...cases.keys()]);
const definitions = {
  submit_job: ['Einen festen Offline-Test einmalig einreihen.',z.strictObject({jobId,testId})],
  get_job: ['Status und Ergebnis eines Auftrags lesen.',z.strictObject({jobId})],
  cancel_job: ['Wartenden oder laufenden Test abbrechen.',z.strictObject({jobId})]
};
const tools = Object.entries(definitions).map(([name,[description,schema]])=>({
  name,description,inputSchema:z.toJSONSchema(schema),
  annotations:{readOnlyHint:name==='get_job',destructiveHint:false,openWorldHint:false}
}));

// Eine Warteschlange pro Prozess. Laufende Prüfungen teilen sich eine Gegenstelle.
async function createService(open=()=>offline.createService('--simulation'), now=()=>performance.now(),
                             timeoutMs=15000) {
  const backend = await open();
  const jobs = new Map();
  let active, closed=false;
  const waiting = job => job.state==='queued' || job.state==='running';
  function ahead(job) {
    if (job.state!=='queued') return 0;
    let count=0;
    for (const other of jobs.values()) {
      if (other===job) break;
      if (waiting(other)) count++;
    }
    return count;
  }
  const snapshot = job => ({source,jobId:job.jobId,testId:job.testId,state:job.state,
    ahead:ahead(job),
    ...(job.result ? {result:structuredClone(job.result)} : {})});
  function finish(job,state,result) {
    clearTimeout(job.timer);
    job.state=state;
    job.result=result;
    job.expires=now()+300000;
    job.controller.abort();
  }
  async function pump() {
    if (closed || active) return;
    const job = [...jobs.values()].find(item=>item.state==='queued');
    if (!job) return;
    active=job;
    job.state='running';
    try {
      const result=await backend.call('run_test',{testId:job.testId},job.controller.signal);
      if (waiting(job)) finish(job,result.error?'failed':'completed',result);
    } catch {
      if (waiting(job)) finish(job,'failed',{error:'simulation-failed'});
    } finally {
      active=undefined;
      setImmediate(pump);
    }
  }
  function call(name,args,abort) {
    const fail=error=>({source,valid:false,error});
    if (closed || abort?.aborted) return fail('cancelled');
    if (!Object.hasOwn(definitions,name)) return fail('permission-denied');
    const input=definitions[name][1].safeParse(args);
    if (!input.success) return fail('invalid-input');
    const {jobId,testId}=input.data;
    for (const [id,item] of jobs) if (item.expires<=now()) jobs.delete(id);
    let job=jobs.get(jobId);
    if (name==='submit_job') {
      if (job) return job.testId===testId ? snapshot(job) : fail('job-conflict');
      if (jobs.size>=16) return fail('queue-full');
      job={jobId,testId,state:'queued',controller:new AbortController(),expires:Infinity};
      job.timer=setTimeout(()=>finish(job,'timeout'),timeoutMs);
      jobs.set(jobId,job);
      setImmediate(pump);
    }
    if (!job) return fail('job-not-found');
    if (name==='cancel_job' && waiting(job)) finish(job,'cancelled');
    return snapshot(job);
  }
  function close() {
    if (closed) return;
    closed=true;
    for (const job of jobs.values()) if (waiting(job)) finish(job,'cancelled');
    jobs.clear();
    backend.close();
  }
  return {call,close};
}
module.exports={source,tools,createService};
