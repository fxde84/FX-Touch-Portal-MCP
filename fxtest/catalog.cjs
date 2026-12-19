'use strict';
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');

function parseProfiles(text) {
  const result = JSON.parse(text);
  // JSON.parse behält bei doppelten Schlüsseln nur den letzten Wert.
  const stack = [];
  for (const match of text.matchAll(/"(?:[^"\\]|\\.)*"|[{}]/g)) {
    const token = match[0];
    if (token === '{') stack.push(new Set());
    else if (token === '}') stack.pop();
    else if (/^\s*:/.test(text.slice(match.index+token.length))) {
      const field = JSON.parse(token);
      if (stack.at(-1).has(field)) throw Error('duplicate-key');
      stack.at(-1).add(field);
    }
  }
  return result;
}

const record = value => value && typeof value === 'object' && !Array.isArray(value);
const identifier = key => /^[a-zA-Z][a-zA-Z0-9_]{0,63}$/.test(key) && !Object.hasOwn(Object.prototype,key);
const label = s => typeof s === 'string' && s.trim() && s.length <= 100 && !/[\x00-\x1f${}]/.test(s);
function compile(profiles, adapters) {
  function check(ok) { if (!ok) throw Error('invalid-profile'); }
  check(record(profiles) && Object.keys(profiles).length > 0);
  check(Object.keys(adapters).length === Object.keys(profiles).length);
  for (const [name,p] of Object.entries(profiles)) {
    check(name !== 'health' && name.length <= 80 && name.split('.').every(identifier) && Object.hasOwn(adapters,name));
    const adapter = adapters[name];
    check(record(p) && Object.keys(p).every(k=>['fields','name','change'].includes(k)));
    check(label(p.name) && record(p.fields) && Object.keys(p.fields).length <= 64);
    check(p.change === adapter.change && (!Object.hasOwn(p,'change') || p.change === true));
    const seen = new Set();
    for (const [key,spec] of Object.entries(p.fields)) {
      check(identifier(key) && key !== 'ticket' && Array.isArray(spec));
      const [title,state,...choices] = spec;
      check(label(title) && typeof state === 'string' && identifier(state) && !seen.has(state));
      seen.add(state);
      check(choices.length && choices.length <= 32 && new Set(choices).size === choices.length);
      const tag = adapter.special?.[key];
      if (tag) check(choices.length === 1 && choices[0] === tag && typeof adapter.decode === 'function');
      else check(choices.every(v=>v === '' || (label(v) && !v.startsWith('@'))));
      Object.freeze(spec);
    }
    for (const field of Object.keys(adapter.special ?? {})) check(Object.hasOwn(p.fields,field));
    Object.freeze(p.fields);
    Object.freeze(p);
  }
  function evaluate(name, value) {
    const profile = profiles[name], adapter = adapters[name], values = {};
    for (const [key,[,,...allowed]] of Object.entries(profile.fields)) {
      const v = value(key);
      if (typeof v !== 'string' || v.includes('${value:') || (!adapter.special?.[key] && !allowed.includes(v))) {
        return {error:'invalid-state',field:key};
      }
      values[key] = v;
    }
    const result = adapter.decode ? adapter.decode(values) : {values};
    return result.error ? result : {name,reply:true,...result,...(profile.change ? {effect:'unverified'} : {})};
  }
  return {profiles:Object.freeze(profiles),evaluate};
}

const profiles = parseProfiles(fs.readFileSync(path.join(__dirname,'profiles.json'),'utf8'));
const adapters = {ping:{}, ...require('./discord.cjs')};
const base = compile(profiles,adapters);
// Auch eine syntaktisch gültige Änderung an IDs oder Wertebereichen braucht einen neuen Vertrag.
const r002 = '54fb1d2c77ef9282376b31b28d588bd2d4b7f1440c1ad114c0cba7fde68ed803';
if (createHash('sha256').update(JSON.stringify(profiles)).digest('hex') !== r002) {
  throw Error('profile-version');
}

// Die fünf Verträge bleiben unverändert. Erweiterungen gelten nur für die Simulation.
function extend(extra) {
  const additions = {};
  for (const [name,profile] of Object.entries(extra)) {
    assert(!Object.hasOwn(profiles,name) && !profile.change);
    additions[name] = {};
  }
  return compile({...profiles,...extra},{...adapters,...additions});
}
module.exports = {base,extend,compile,parseProfiles};
