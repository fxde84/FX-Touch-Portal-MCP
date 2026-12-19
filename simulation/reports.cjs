'use strict';
const {randomUUID} = require('node:crypto');

const limits = Object.freeze({ttlMs:300000,capacity:16,maxBytes:16384});
function reports(now=()=>performance.now()) {
  const records = new Map();
  function prune() {
    const time = now();
    for (const [id,item] of records) if (item.expires <= time) records.delete(id);
  }
  function save(result) {
    prune();
    const reportId = randomUUID();
    const report = {reportId,...result};
    const json = JSON.stringify(report);
    if (Buffer.byteLength(json) > limits.maxBytes) throw Error('size');
    if (records.size === limits.capacity) records.delete(records.keys().next().value);
    records.set(reportId,{json,expires:now()+limits.ttlMs});
    return report;
  }
  function get(id) {
    prune();
    const record = records.get(id);
    return record && JSON.parse(record.json);
  }
  return {save,get,clear:()=>records.clear()};
}
module.exports = {reports,limits};
