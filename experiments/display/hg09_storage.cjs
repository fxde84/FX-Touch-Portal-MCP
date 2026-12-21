'use strict';
const {randomBytes} = require('node:crypto');

// Läuft nur im Dokument. Keine Übertragung von Messwerten oder Speicherinhalten.
function measure(key,mark,phase) {
  const show = (id,text)=>{document.getElementById(id).textContent=text;};
  const status = value=>value===mark?'OK':value===null?'LEER':'FREMD';
  show('secure',window.isSecureContext?'JA':'NEIN');
  show('crypto',window.crypto?.subtle?'JA':'NEIN');
  for (const [id,type] of [['local','localStorage'],['session','sessionStorage']]) {
    try {
      const store = window[type];
      const before = store.getItem(key);
      if (phase==='write' && before===null) store.setItem(key,mark);
      if (phase==='remove' && before===mark) store.removeItem(key);
      show(id,status(store.getItem(key)));
    } catch { show(id,'FEHLER'); }
  }

  // Beim Lesen einer fehlenden Datenbank die implizite Neuanlage abbrechen.
  function indexed() {
    return new Promise(resolve=>{
      let missing = false, done = false;
      const finish = value=>{
        if (done) return;
        done = true;
        clearTimeout(timer);
        resolve(value);
      };
      const timer = setTimeout(()=>finish('ZEIT'),5000);
      const req = indexedDB.open(key);
      req.onblocked = ()=>finish('BLOCK');
      req.onupgradeneeded = ()=>{
        if (done || phase!=='write') {
          missing = true;
          req.transaction.abort();
          return;
        }
        req.result.createObjectStore('probe').add(mark,'value');
      };
      req.onerror = ()=>finish(missing?'LEER':'FEHLER');
      req.onsuccess = ()=>{
        const db = req.result;
        if (done) return db.close();
        if (db.version!==1 || db.objectStoreNames.length!==1 || !db.objectStoreNames.contains('probe')) {
          db.close();
          return finish('FREMD');
        }
        const tx = db.transaction('probe','readonly');
        const store = tx.objectStore('probe');
        const read = store.get('value');
        const count = store.count();
        tx.onabort = ()=>{db.close();finish('FEHLER');};
        tx.oncomplete = ()=>{
          db.close();
          if (done) return;
          if (count.result!==1 || read.result!==mark) return finish('FREMD');
          if (phase!=='remove') return finish('OK');
          const deletion = indexedDB.deleteDatabase(key);
          deletion.onsuccess = ()=>finish('LEER');
          deletion.onerror = ()=>finish('FEHLER');
          deletion.onblocked = ()=>finish('BLOCK');
        };
      };
    });
  }
  indexed().then(value=>show('db',value),()=>show('db','FEHLER'));
}

function createProbe() {
  const key = 'hg09-probe-'+randomBytes(16).toString('hex');
  const mark = randomBytes(16).toString('hex');
  let serial = 0, phase = 'write';
  function render() {
    const action = phase;
    if (action==='write') phase='read';
    const label = {write:'SETZEN',read:'LESEN',remove:'LÖSCHEN'}[action];
    return '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'+
      '<style>body{margin:0;background:#10273c;color:white;font:600 min(11vh,5vw) system-ui;text-align:center}'+
      'header{background:#125d59;padding:3vh 0}main{display:grid;grid-template-columns:repeat(3,1fr);margin:5vh 0}'+
      'b{display:block;color:#9cf3dd}</style>'+
      '<header>'+label+' #'+(++serial)+'</header><main><div>Lokal<b id="local">…</b></div>'+
      '<div>Sitzung<b id="session">…</b></div><div>DB<b id="db">…</b></div></main>'+
      'Sicher <span id="secure">…</span> · Crypto <span id="crypto">…</span>'+
      '<button type="button" style="display:block;margin:2vh auto;font-size:9vh" onclick="location.reload()">Neu laden</button>'+
      '<script>('+measure.toString()+')(...'+JSON.stringify([key,mark,action])+')</script>';
  }
  return {render,remove(){phase='remove';},verify(){
    if (phase!=='remove') throw Error('cleanup-required');
    phase='read';
  }};
}
module.exports = {createProbe};
