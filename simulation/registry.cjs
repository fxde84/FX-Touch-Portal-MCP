'use strict';
const {extend} = require('../apps/touch-portal-plugin/fxtest/catalog.cjs');
const {ids,profiles} = require('../apps/touch-portal-plugin/fxtest/core.cjs');
const discord = require('../integrations/discord/discord.cjs');

// Nur hier werden zusätzliche Adapter registriert. Keine Eingabe wählt ein Modul.
const adapters = [discord,require('../integrations/media/media.cjs'),require('../integrations/obs/obs.cjs')];
const catalog = extend(Object.assign({}, ...adapters.map(a=>a.extra)));
const fixtures = {ping:()=>({})};
const normalize = new Map();
const direct = new Map(), cases = new Map(), descriptions = [];

for (const adapter of adapters) {
  for (const [profile,fields] of Object.entries(adapter.fields)) {
    const tp = adapter.fixtures?.[profile];
    const reader = adapter.direct?.[profile];
    if (Boolean(tp) === Boolean(reader) || fixtures[profile] || direct.has(profile)) throw Error('profile');
    if (tp) {
      if (!catalog.profiles[profile] || catalog.profiles[profile].change) throw Error('profile');
      fixtures[profile] = tp;
      if (adapter.normalize?.[profile]) normalize.set(profile,adapter.normalize[profile]);
    } else {
      if (catalog.profiles[profile]) throw Error('profile');
      direct.set(profile,reader);
    }
    const ref = ids(profile);
    descriptions.push({profile,version:adapter.version,fields,access:'read',device:'untested',
      source:tp ? 'simulated-touch-portal' : 'synthetic-direct',
      event:tp ? ref.event : null, action:tp ? ref.action : null,
      localOnly:!Object.hasOwn(profiles,profile),
      capabilities:['snapshot','fixed-tests']});
  }
  for (const [id,entry] of Object.entries(adapter.cases)) {
    if (cases.has(id) || !entry.profiles.length || !entry.profiles.every(p=>Object.hasOwn(adapter.fields,p))) {
      throw Error('case');
    }
    cases.set(id,entry);
  }
}
const readable = descriptions.map(d=>d.profile);
module.exports = {catalog,fixtures,direct,cases,descriptions,readable,normalize};
