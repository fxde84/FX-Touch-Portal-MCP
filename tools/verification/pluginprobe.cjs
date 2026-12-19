'use strict';
// Ping mit dem tatsächlichen Plugin-Code, aber nur mit lokaler Testgegenstelle.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const net = require('node:net');
const {once} = require('node:events');
const {setTimeout:wait} = require('node:timers/promises');
const {createInterface} = require('node:readline');
const {createHash} = require('node:crypto');
const manifest = require('../../references/r002-entry.json');
const {actions,events} = manifest.categories[0];
const work = path.resolve(__dirname,'../../.build');
const timeoutMs = 350;
const plans = [
  ['P01','reply','reply'],['P02','down','timeout'],['P03','up','timeout'],
  ['P04','down-up','timeout'],['P05','down-up-reply','reply'],
  ['P06','unrelated','timeout'],['P07','previous-ticket','timeout'],
  ['P08','previous-then-current','reply'],['P09','missing-ticket','timeout'],
  ['P10','duplicate-field','invalid-state'],['P11','extra-field','invalid-state'],
  ['P12','busy','reply'],['P13','disconnect','disconnected']
];

async function probe(core,revision,dir) {
  const ref = core.ids('ping');
  const event = events.find(e=>e.id===ref.event);
  const action = actions.find(a=>a.id===ref.action);
  assert.equal(action.type,'communicate');
  assert.equal(event.localstates[0].id,ref.ticket);
  assert.deepEqual(action.data.map(d=>d.id),[ref.field('ticket')]);
  const server = net.createServer();
  server.listen(0,'127.0.0.1');
  await once(server,'listening');
  const stop = core.bridge(dir,server.address().port,timeoutMs);
  const rows = [];
  let previous,host;
  try {
    [host] = await once(server,'connection');
    host.on('error',()=>{});
    const input=createInterface({input:host})[Symbol.asyncIterator]();
    const next=async()=>JSON.parse((await input.next()).value);
    const post=p=>host.write(JSON.stringify(p)+'\n');
    assert.deepEqual(await next(),{type:'pair',id:manifest.id});
    post({type:'info',sdkVersion:13});
    for (let i=0;i<200 && !fs.existsSync(core.session(dir));i++) await wait(10);
    assert.deepEqual(await core.query(dir,'health'),{paired:true});
    for (const [id,scenario,expected] of plans) {
      const result=core.query(dir,'ping');
      const trigger=await next();
      assert.equal(trigger.type,'triggerEvent');
      assert.equal(trigger.eventId,event.id);
      const ticket=trigger.states[ref.ticket];
      assert.match(ticket,/^[0-9a-f]{48}$/);
      assert.notEqual(ticket,previous?.data[0]?.value);
      const message={type:'action',pluginId:manifest.id,actionId:action.id,
        data:[{id:action.data[0].id,value:ticket}]};
      switch (scenario) {
        case 'reply': post(message); break;
        case 'down': case 'up': post({...message,type:scenario}); break;
        case 'down-up': case 'down-up-reply':
          post({...message,type:'down'});
          post({...message,type:'up'});
          if (scenario==='down-up-reply') post(message);
          break;
        case 'unrelated': post({...message,actionId:'demo.other'}); break;
        case 'previous-ticket': post(previous); break;
        case 'previous-then-current': post(previous); post(message); break;
        case 'missing-ticket': post({...message,data:[]}); break;
        case 'duplicate-field': post({...message,data:[...message.data,...message.data]}); break;
        case 'extra-field': post({...message,data:[...message.data,{id:'demo',value:'PRIVATE_MARKER'}]}); break;
        case 'busy':
          assert.deepEqual(await core.query(dir,'ping'),{error:'busy'});
          post(message);
          break;
        case 'disconnect': host.destroy(); break;
        default: throw Error('unregistered');
      }
      const answer=await result;
      assert.doesNotMatch(JSON.stringify(answer),/PRIVATE_MARKER|[0-9a-f]{48}/);
      if (answer.reply) assert.deepEqual(answer,{name:'ping',reply:true,values:{}});
      const actual=answer.reply===true?'reply':answer.error;
      const historical=revision==='r002' && ['P10','P11'].includes(id);
      assert.equal(actual,historical?'reply':expected,id);
      rows.push({id,scenario,expected,actual,meetsContract:actual===expected});
      previous=message;
    }
  } finally {
    host?.destroy();
    stop();
    server.close();
  }
  assert.equal(fs.existsSync(core.session(dir)),false);
  return {revision,paired:true,sessionClosed:true,
    passed:rows.filter(r=>r.meetsContract).length,rows};
}

async function main() {
  assert.deepEqual(process.argv.slice(2),['--simulation']);
  fs.mkdirSync(work,{recursive:true});
  assert.equal(fs.realpathSync(work),work);
  const folder=fs.mkdtempSync(path.join(work,'pluginprobe-'));
  const copies=[];
  try {
    // Ausschließlich die zwei historischen Referenzdateien mit bekannten Prüfsummen.
    const source=require('../../references/evidence/uebergang/quellabgleich.json');
    for (const name of ['core.cjs','profiles.json']) {
      const rel='fxtest/'+name;
      const blob=fs.readFileSync(path.join(__dirname,'../../references/r002',rel));
      const hash=source.find(s=>s.ziel===rel).sha256;
      assert.equal(createHash('sha256').update(blob).digest('hex'),hash);
      const target=path.join(folder,name);
      fs.writeFileSync(target,blob,{flag:'wx'});
      copies.push(target);
    }
    const old=await probe(require(copies[0]),'r002',folder);
    const current=await probe(require('../../apps/touch-portal-plugin/fxtest/core.cjs'),'r003',folder);
    const holdActions=actions.filter(a=>a.lines?.onhold?.length).length;
    assert.equal(holdActions,0);
    console.log(JSON.stringify({source:'simulation',transport:'loopback',timeoutMs,
      profile:'ping',live:false,phone:null,holdActions,old,current},null,2));
  } finally {
    for (const file of copies) fs.unlinkSync(file);
    fs.rmdirSync(folder);
  }
}
const deadline=setTimeout(()=>{console.error('Ping-Prüfung: Zeitgrenze');process.exit(2);},20000);
main().catch(e=>{console.error('Ping-Prüfung abgebrochen',e.stack?.match(/pluginprobe\.cjs:(\d+)/)?.[1]??'');
  process.exitCode=1;}).finally(()=>clearTimeout(deadline));
