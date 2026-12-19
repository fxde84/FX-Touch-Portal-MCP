'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {compile,parseProfiles,base,extend} = require('../apps/touch-portal-plugin/fxtest/catalog.cjs');
const {cards} = require('../integrations/discord/discord.cjs');

test('B05 · geschlossene Profile und eindeutige Schlüssel', () => {
  assert.throws(()=>parseProfiles('{"p":{},"p":{}}'));
  assert.throws(()=>parseProfiles('{"fields":{"key":1,"ke\\u0079":2}}'));
  const valid = {name:'Test',fields:{field:['Feld','field','On','Off']}};
  for (const profile of [null,{}, {...valid,other:true}, {...valid,change:true},
    ...[[],['Test','state'],['Test',false,'Off'],['Test','state','On','On'],['Test','state','@id'],
        ['Test','state','${value:x}'],['Test','state','X'.repeat(101)]].map(field=>({name:'Test',fields:{field}}))]) {
    assert.throws(()=>compile({test:profile},{test:{}}));
  }
  assert.throws(()=>extend({ping:valid}));
  assert.throws(()=>extend({'demo.write':{...valid,change:true}}));
});

test('B06 · Leerwerte, Karten, Sprechwechsel, Abweichungen und Datenlimits', () => {
  const decode = (count,changes={}) => {
    const raw = {...cards(count),...changes};
    const result = base.evaluate('discord.cards',key=>raw[key]);
    assert.doesNotMatch(JSON.stringify(result),/PRIVATE_MARKER|987654321|iVBOR/);
    return result;
  };
  for (let count=0; count<=7; count++) {
    const result = decode(count);
    assert.equal(result.count,count);
    assert.ok(result.slots.every(s=>s.ok));
    assert.equal(result.slots.filter(s=>s.occupied).length,Math.min(count,6));
  }
  assert.equal(decode(0,{connected:'Disconnected',voice:'No',list:'<None>'}).connected,'Disconnected');
  assert.equal(decode(0,{voice:'No'}).voice,'No');
  assert.equal(decode(0,{connected:''}).connected,'unknown');
  assert.equal(decode(1,{Speaking0:'Off'}).slots[0].speaking,false);
  assert.equal(decode(1,{list:'1',id0:'1'}).slots[0].matches,true);
  for (const override of [{id0:'2'},{nick0:' '},{avatar0:''},{avatar0:'PRIVATE_MARKER'}]) {
    assert.equal(decode(1,override).slots[0].ok,false);
  }
  for (const override of [{list:'1|1'},{nick0:'x'.repeat(129)},{id0:'1'.repeat(23)},
    {id0:'PRIVATE_MARKER'},{voice:0},{avatar0:'${value:x}'},{connected:undefined}]) {
    assert.equal(decode(1,override).error,'invalid-state');
  }
});

test('B06 · Nachrücken aus sieben Positionen, Zwischenzustand und Sprechwechsel',()=>{
  const read=raw=>{
    const result=base.evaluate('discord.cards',key=>raw[key]);
    assert.doesNotMatch(JSON.stringify(result),/PRIVATE_MARKER|987654321|iVBOR/);
    return result;
  };
  const full=cards(7), ids=full.list.split('|');
  for (let removed=0;removed<7;removed++) {
    const next=ids.filter((_,i)=>i!==removed);
    const partial={...full,list:next.join('|')};
    const early=read(partial);
    assert.deepEqual(early.slots.map(s=>s.matches),next.map((_,i)=>i<removed));
    const updated={...partial};
    for (let i=0;i<6;i++) {
      updated['id'+i]=next[i];
      updated['Speaking'+i]=i===5?'On':'Off';
    }
    const after=read(updated);
    assert.equal(after.count,6);
    assert.ok(after.slots.every(s=>s.ok && s.occupied));
    assert.deepEqual(after.slots.map(s=>s.speaking),[false,false,false,false,false,true]);
  }
  const empty=read({...cards(0),list:'<None>',connected:'Disconnected',voice:'No'});
  assert.ok(empty.slots.every(s=>s.ok && !s.speaking && !s.occupied));
  const stale=read({...cards(0),Speaking5:'On'});
  assert.equal(stale.slots[5].ok,false);
});

test('B06 · alle 29 Discord-Zustands-IDs, Startwerte und ungültige Einzelfelder',()=>{
  const seen=new Set();
  for (const [name,raw] of [['discord.cards',cards(1)],['discord.status',{mic:'On',deaf:'Off',voice:'Yes'}]]) {
    for (const [field,[,id]] of Object.entries(base.profiles[name].fields)) {
      seen.add(id);
      for (const bad of [undefined,null,false,0,'${value:PRIVATE_MARKER}']) {
        const result=base.evaluate(name,k=>k===field?bad:raw[k]);
        assert.deepEqual(result,{error:'invalid-state',field});
      }
    }
  }
  assert.equal(seen.size,29);
  const initial={...cards(0),connected:'',list:'<None>',voice:'No'};
  const blank=base.evaluate('discord.cards',k=>initial[k]);
  assert.equal(blank.connected,'unknown');
  assert.equal(blank.count,0);
  assert.ok(blank.slots.every(s=>s.ok && !s.speaking && !s.occupied));
  for (const [name,field] of [['discord.status','mic'],['discord.cards','voice']]) {
    const absent=base.evaluate(name,()=> '');
    assert.deepEqual(absent,{error:'invalid-state',field});
  }
});
