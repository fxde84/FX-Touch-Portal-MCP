'use strict';
// B14. Keine freien Profile, kein Zugriff auf den installierten Client.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {setTimeout:wait} = require('node:timers/promises');
const {Client} = require('@modelcontextprotocol/client');
const {StdioClientTransport} = require('@modelcontextprotocol/client/stdio');
const {createInterface} = require('node:readline');

const minutes = 12;
const limits = {minutes,periodMs:1000,replyMs:3500,maxRssMiB:256,maxHeapMiB:128,
  maxRssGrowthMiB:64,maxSockets:10,maxTimers:12,closeMs:5000};
const files = ()=>fs.readdirSync('.build').filter(n=>n.startsWith('isolated-')).sort();
const mib = n=>Math.round(n/1048576*10)/10;
const counters = {};
let peakMs = 0;
async function run() {
  assert.deepEqual(process.argv.slice(2),['--simulation']);
  fs.mkdirSync('.build',{recursive:true});
  const before = files();
  const samples = [];
  let errors=0;
  const client = new Client({name:'fx-dauerlauf',version:'1.0.0'});
  const transport = new StdioClientTransport({command:process.execPath,stderr:'pipe',
    args:['--require','./tools/verification/laufzeit-messung.cjs','mcp.cjs','--simulation']});
  createInterface({input:transport.stderr}).on('line',line=>{
    try {
      const row = JSON.parse(line);
      if (!['start','sample','exit'].includes(row.event) ||
          !['rss','heapUsed','sockets','timers'].every(k=>Number.isSafeInteger(row[k]))) throw Error();
      samples.push(row);
    } catch { errors++; }
  });
  client.onerror=()=>errors++;
  const call = async (name,args={})=>{
    const start=performance.now();
    const res=await client.callTool({name,arguments:args},{timeout:limits.replyMs});
    peakMs=Math.max(peakMs,performance.now()-start);
    const d=res.structuredContent;
    assert.equal(d.source,'simulation');
    assert.equal(Boolean(res.isError),Boolean(d.error));
    assert.deepEqual(JSON.parse(res.content[0].text),d);
    assert.doesNotMatch(JSON.stringify(d),/PRIVATE_MARKER|iVBOR|secret|session\.json|[0-9a-f]{48}/);
    counters[name]=(counters[name]??0)+1;
    return d;
  };
  let elapsedMs,closeMs,completed=0,expiryChecks=0,earlyChecks=0,skipped=0;
  try {
    await client.connect(transport,{timeout:5000});
    assert.equal((await client.listTools()).tools.length,5);
    const {profiles,limits:policy}=await call('list_profiles');
    assert.equal(policy.ttlMs,300000);
    assert.equal(profiles.length,5);
    const ids=profiles.map(p=>p.profile);
    const started=performance.now();
    let next=started,record=null;
    const cases=['D01','M01','O03'];
    while (performance.now()-started<minutes*60000) {
      if (next>performance.now()) await wait(next-performance.now());
      if (performance.now()-started>=minutes*60000) break;
      if (!record) {
        const testId=cases[expiryChecks];
        const d=await call('run_test',{testId});
        assert.equal(d.report.outcome,'passed');
        record={at:performance.now(),id:d.report.reportId,testId,checked:false};
      }
      const age=performance.now()-record.at;
      if (age>=301000 || (!record.checked && age>=285000)) {
        const result=await call('get_test_report',{reportId:record.id});
        if (age>=301000) {
          assert.equal(result.error,'report-not-found');
          expiryChecks++;
          record=null;
        } else {
          assert.equal(result.report.testId,record.testId);
          record.checked=true;
          earlyChecks++;
        }
      }
      const profile=ids[completed%ids.length];
      const data=await call('get_states',{profile});
      assert.ok(!data.error && data.state);
      assert.equal(data.valid,profile!=='tp.obs.stream.status');
      if (completed%10===0) {
        assert.equal((await call('get_status',{roundtrip:true})).roundtrip,'passed');
        assert.equal(files().filter(f=>!before.includes(f)).length,1);
      }
      completed++;
      next+=limits.periodMs;
      while(next<performance.now()) {skipped++; next+=limits.periodMs;}
    }
    elapsedMs=Math.round(performance.now()-started);
  } finally {
    const end=performance.now();
    await client.close();
    while (performance.now()-end<limits.closeMs &&
          (files().some(f=>!before.includes(f)) || samples.at(-1)?.event!=='exit')) await wait(50);
    closeMs=Math.round(performance.now()-end);
  }
  const last=samples.at(-1), active=samples.filter(r=>r.event==='sample');
  const peak=k=>Math.max(...active.map(r=>r[k]));
  const median=rows=>rows.map(r=>r.rss).sort((a,b)=>a-b)[Math.floor(rows.length/2)];
  const growth=active.length>=24?mib(median(active.slice(-12))-median(active.slice(0,12))):null;
  const checks={
    duration:elapsedMs>=minutes*60000-5 && elapsedMs<=minutes*60000+5000,
    samples:active.length>=minutes*11 && completed>=minutes*59,
    replies:peakMs<=limits.replyMs && errors===0,
    reports:earlyChecks===2 && expiryChecks===2,
    rss:peak('rss')<=limits.maxRssMiB*1048576 && growth!==null && growth<=limits.maxRssGrowthMiB,
    heap:peak('heapUsed')<=limits.maxHeapMiB*1048576,
    handles:peak('sockets')<=limits.maxSockets && peak('timers')<=limits.maxTimers &&
      last?.sockets===samples[0]?.sockets && last?.timers===samples[0]?.timers,
    exit:samples[0]?.event==='start' && last?.event==='exit' && closeMs<=limits.closeMs,
    cleanup:JSON.stringify(files())===JSON.stringify(before)
  };
  const passed=Object.values(checks).every(Boolean);
  console.log(JSON.stringify({source:'simulation',transport:'stdio',live:false,limits,elapsedMs,
    completed,skipped,counters,errors,earlyChecks,expiryChecks,peakReplyMs:Math.ceil(peakMs),
    measurements:active.length,peakRssMiB:mib(peak('rss')),peakHeapMiB:mib(peak('heapUsed')),
    rssMedianGrowthMiB:growth,peakSockets:peak('sockets'),peakTimers:peak('timers'),
    initial:samples[0],last,closeMs,checks,passed},null,2));
  if (!passed) process.exitCode=1;
}
run().catch(e=>{console.error('B14 abgebrochen',e.code==='ERR_ASSERTION'?'Prüfabweichung':'Prozessfehler',
  e.stack?.match(/dauerlauf\.cjs:(\d+)/)?.[1]??'');process.exitCode=1;});
