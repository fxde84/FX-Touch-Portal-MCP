'use strict';
const {createProbe} = require('./hg09_storage.cjs');

// Nur die lokale Prüfsteuerung darf die Phase wechseln. Kein eigener Listener.
function storageHandler(host,path) {
  if (!/^\/[0-9a-f]{32}$/.test(path)) throw Error('invalid-path');
  const probe = createProbe();
  let count = 0;
  function handle(req,res) {
    res.setHeader('Cache-Control','no-store');
    res.setHeader('Referrer-Policy','no-referrer');
    res.setHeader('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'");
    if (req.method!=='GET') return res.writeHead(405).end();
    if (req.headers.host!==host || req.url!==path) return res.writeHead(404).end();
    res.setHeader('Content-Type','text/html; charset=utf-8');
    count++;
    res.end(probe.render());
  }
  return {handle,remove:probe.remove,verify:probe.verify,count:()=>count};
}
module.exports = {storageHandler};
