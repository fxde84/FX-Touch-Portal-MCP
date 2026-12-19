const fs=require('node:fs'),net=require('node:net'),assert=require('node:assert/strict');
const {once}=require('node:events'),{setTimeout:wait}=require('node:timers/promises');
const {bridge,query,session}=require('./fxtest/core.cjs');
const manifest=JSON.parse(fs.readFileSync('fxtest/entry.tp')),cat=manifest.categories[0];
async function main(){
  const dir=fs.mkdtempSync('./probe-'),server=net.createServer();
  server.listen(0,'127.0.0.1');await once(server,'listening');
  const stop=bridge(dir,server.address().port,450);
  try{
    const [tp]=await once(server,'connection');
    const input=require('node:readline').createInterface({input:tp})[Symbol.asyncIterator]();
    const next=async()=>JSON.parse((await input.next()).value);
    const post=p=>tp.write(JSON.stringify(p)+'\n');
    assert.deepEqual(await next(),{type:'pair',id:manifest.id});
    tp.write('{"type":"in');tp.write('fo","sdkVersion":13}\n');
    for(let i=0;i<100&&!fs.existsSync(session(dir));i++)await wait(10);
    const run=(n,c)=>query(dir,n,c);
    assert.deepEqual(await run('health'),{paired:true});
    console.log('OK Pairing, fragmentierte Info, lokaler Client');
    assert.equal((await run('other')).error,'unknown');
    assert.equal((await run('discord.target')).error,'confirm-required');
    const bad=net.connect(JSON.parse(fs.readFileSync(session(dir))).port,'127.0.0.1');
    bad.write('{"name":"ping","secret":"wrong"}\n');await once(bad,'close');
    console.log('OK unbekannter Test, fehlende Bestätigung und falscher Schlüssel abgewiesen');
    const reply=async(index,values=[])=>{
      const ev=await next(),e=cat.events[index],a=cat.actions[index];
      assert.equal(ev.type,'triggerEvent');assert.equal(ev.eventId,e.id);
      const ticket=ev.states[e.localstates[0].id];assert.match(ticket,/^[a-f0-9]{48}$/);
      return {type:'action',actionId:a.id,data:a.data.map(({id},i)=>({id,value:i?values[i-1]:ticket}))};
    };
    let q=run('ping'),old=await reply(0);
    assert.equal((await run('ping')).error,'busy');
    post(old);assert.equal((await q).reply,true);
    q=run('ping');const fresh=await reply(0);post(old);assert.equal((await q).error,'timeout');
    console.log('OK Rundlauf, Parallelzugriff, alte Antwort und Zeitüberschreitung');
    q=run('discord.status');post(fresh);post(await reply(1,['On','Off','Yes']));
    assert.deepEqual((await q).values,{mic:'On',deaf:'Off',voice:'Yes'});
    q=run('discord.status');post(await reply(1,['Off','On']));
    assert.deepEqual(await q,{error:'invalid-state',field:'voice'});
    console.log('OK Discord-Status, falsche Aktion, fehlender Wert');
    for(const [i,n] of [[2,'discord.target'],[3,'discord.return']]){
      q=run(n,true);post(await reply(i));assert.equal((await q).effect,'unverified');
    }
    console.log('OK beide Textkanalabläufe ohne behaupteten Wirkungsnachweis');
    const png=fs.readFileSync('sample.png').toString('base64');
    const cards=async (change={})=>{
      const raw={connected:'Connected',voice:'Yes',list:'123|456'};
      for(let i=0;i<6;i++)Object.assign(raw,{['id'+i]:['123','456'][i]||'',['nick'+i]:i<2?'Testname':'',['avatar'+i]:i<2?png:'',['Speaking'+i]:i===0?'On':'Off'});
      Object.assign(raw,change);
      const result=run('discord.cards');post(await reply(4,Object.keys(require('./fxtest/profiles.json')['discord.cards'].fields).map(k=>raw[k])));return result
    };
    const seen=await cards();assert.equal(seen.count,2);assert(seen.slots.every(s=>s.ok));assert(seen.slots[0].speaking);
    assert(!JSON.stringify(seen).includes('Testname'));assert(!JSON.stringify(seen).includes('123'));
    assert(!(await cards({id0:''})).slots[0].ok);
    assert(!(await cards({avatar1:'kaputt'})).slots[1].ok);
    assert(!(await cards({nick1:''})).slots[1].ok);
    assert.equal((await cards({nick1:'${value:user_1_nick}'})).error,'invalid-state');
    assert((await cards({list:'<None>',id0:'',id1:'',nick0:'',nick1:'',avatar0:'',avatar1:'',Speaking0:'Off',voice:'No',connected:'Disconnected'})).slots.every(s=>s.ok));
    console.log('OK sechs Karten, Abgleich Liste, Bild, Name, Sprechen, fehlende Werte, leerer Kanal und Datenschutz');
    q=run('ping');await reply(0);tp.destroy();
    assert.equal((await q).error,'disconnected');assert(!fs.existsSync(session(dir)));
    console.log('OK Verbindungsabbruch und Bereinigung der Sitzung');
  }finally{stop();server.close();fs.rmdirSync(dir)}
}
const watchdog=setTimeout(()=>process.exit(2),5000);
main().then(()=>clearTimeout(watchdog)).catch(()=>{console.error('Simulation fehlgeschlagen');process.exit(1)});
