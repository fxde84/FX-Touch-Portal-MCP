'use strict';
const assert = require('node:assert/strict');
const test = require('node:test');
const http = require('node:http');
const net = require('node:net');
const {once} = require('node:events');
const {createInterface} = require('node:readline');
const {spawn} = require('node:child_process');
const {chromium} = require('playwright');
const {startStorageReader,maxLifetimeMs,bindingPort} = require('./hg09_storage_reader.cjs');

const host = '127.0.0.1';

function request(url,{method = 'GET',path,headers = {},body} = {}) {
  return new Promise((resolve,reject) => {
    const options = {method,headers,agent:false};
    if (path !== undefined) options.path = path;
    const req = http.request(url,options,res => {
      let text = '';
      res.setEncoding('utf8');
      res.on('data',chunk => { text += chunk; });
      res.on('end',() => resolve({status:res.statusCode,headers:res.headers,text}));
      res.on('error',reject);
    });
    req.on('error',reject);
    req.setTimeout(3000,() => req.destroy(Error('test-timeout')));
    req.end(body);
  });
}

async function openSocket(url) {
  const {hostname,port} = new URL(url);
  const socket = net.createConnection({host:hostname,port:Number(port)});
  await once(socket,'connect');
  socket.on('error',() => {});
  return socket;
}

function expectDocument(response,label,serial) {
  assert.equal(response.status,200);
  assert.ok(response.text.includes('<header>'+label+' #'+serial+'</header>'));
  assert.equal(response.headers['cache-control'],'no-store');
  assert.equal(response.headers['referrer-policy'],'no-referrer');
  assert.ok(response.headers['content-security-policy'].includes("default-src 'none'"));
  assert.equal(response.headers.connection,'close');
}

test('HG09 Speicherleser · feste IPv4-Profile und Laufzeitgrenzen',async () => {
  for (const address of [undefined,null,'0.0.0.0','127.0.0.2','localhost','::1',
    '169.254.1.2','172.15.0.1','172.32.0.1','192.169.0.1','8.8.8.8'])
    await assert.rejects(startStorageReader({host:address}),/invalid-host/);
  assert.equal(bindingPort(host),0);
  for (const address of ['10.0.0.1','172.16.0.1','172.31.0.1','192.168.0.1'])
    assert.equal(bindingPort(address),48180);
  assert.equal(maxLifetimeMs,2700000);
  for (const lifetimeMs of [0,-1,1.5,NaN,Infinity,'100',maxLifetimeMs+1])
    await assert.rejects(startStorageReader({host,lifetimeMs}),/invalid-lifetime/);
  await assert.rejects(startStorageReader({host,signal:{aborted:false}}),/invalid-signal/);
  const abort = new AbortController();
  abort.abort();
  await assert.rejects(startStorageReader({host,signal:abort.signal}),/cancelled/);
});

test('HG09 Speicherleser · exakter Host, Route, Methoden und lokale Phasen',async t => {
  const reader = await startStorageReader({host});
  t.after(() => reader.close());
  const {pathname,host:authority} = new URL(reader.url);
  assert.ok(/^\/[0-9a-f]{32}$/.test(pathname));
  assert.equal(reader.count(),0);
  assert.throws(() => reader.verify(),/cleanup-not-served/);
  for (const [options,status] of [
    [{method:'POST'},405],
    [{method:'HEAD'},405],
    [{path:'/state'},404],
    [{path:'/remove'},404],
    [{path:pathname+'?phase=remove'},404],
    [{path:pathname+'/verify'},404],
    [{headers:{Host:'other.invalid'}},404],
    [{headers:{Host:authority.split(':')[0]}},404],
    [{headers:{'Content-Length':'1'},body:'x'},400]
  ]) {
    assert.equal((await request(reader.url,options)).status,status);
    assert.equal(reader.count(),0);
  }
  const socket = await openSocket(reader.url);
  let raw = '';
  socket.setEncoding('utf8');
  socket.on('data',chunk => { raw += chunk; });
  const disconnected = new Promise(resolve => socket.once('close',resolve));
  socket.write('GET '+pathname+' HTTP/1.1\r\nHost: '+authority+
    '\r\nHost: other.invalid\r\nConnection: close\r\n\r\n');
  await disconnected;
  assert.ok(raw.startsWith('HTTP/1.1 400'));
  assert.equal(reader.count(),0);

  expectDocument(await request(reader.url),'SETZEN',1);
  expectDocument(await request(reader.url),'LESEN',2);
  reader.remove();
  assert.throws(() => reader.verify(),/cleanup-not-served/);
  assert.equal((await request(reader.url,{path:pathname+'?phase=read'})).status,404);
  assert.throws(() => reader.verify(),/cleanup-not-served/);
  expectDocument(await request(reader.url),'LÖSCHEN',3);
  reader.verify();
  expectDocument(await request(reader.url),'LESEN',4);
  assert.equal(reader.count(),4);
  assert.equal(await reader.close(),'closed');
  assert.equal(await reader.close(),'closed');
  assert.equal(await reader.closed,'closed');
  assert.throws(() => reader.remove(),/reader-closed/);
  await assert.rejects(request(reader.url),{code:'ECONNREFUSED'});
});

test('HG09 Speicherleser · getrennte Kontrollinstanz und Sperre bei Abbruch',async t => {
  const first = await startStorageReader({host});
  t.after(() => first.close());
  const abort = new AbortController();
  const second = await startStorageReader({host,signal:abort.signal});
  t.after(() => second.close());
  expectDocument(await request(first.url),'SETZEN',1);
  assert.equal(second.count(),0);
  expectDocument(await request(second.url),'SETZEN',1);

  const socket = await openSocket(second.url);
  const disconnected = new Promise(resolve => socket.once('close',resolve));
  socket.write('GET /');
  abort.abort();
  assert.equal(await second.closed,'aborted');
  await disconnected;
  assert.throws(() => second.verify(),/reader-closed/);
  await assert.rejects(request(second.url),{code:'ECONNREFUSED'});
  expectDocument(await request(first.url),'LESEN',2);

  const pending = new AbortController();
  const startup = startStorageReader({host,signal:pending.signal});
  pending.abort();
  await assert.rejects(startup,/cancelled/);
});

test('HG09 Speicherleser · Laufzeitende schließt Listener und offene Verbindung',async t => {
  const reader = await startStorageReader({host,lifetimeMs:750});
  t.after(() => reader.close());
  const socket = await openSocket(reader.url);
  const disconnected = new Promise(resolve => socket.once('close',resolve));
  socket.write('GET /');
  assert.equal(await reader.closed,'expired');
  await disconnected;
  assert.equal(reader.count(),0);
  assert.throws(() => reader.remove(),/reader-closed/);
  await assert.rejects(request(reader.url),{code:'ECONNREFUSED'});
});

test('HG09 Speicherleser · Chrome über Loopback, lesbare Marke und Bereinigung',
  {timeout:30000},async t => {
    const reader = await startStorageReader({host});
    t.after(() => reader.close());
    const browser = await chromium.launch({channel:'chrome',headless:true,
      args:['--disable-background-networking']});
    t.after(() => browser.close());
    const context = await browser.newContext({serviceWorkers:'block',
      viewport:{width:360,height:120}});
    await context.route('**/*',route => {
      const req = route.request();
      if (req.url() === reader.url && req.method() === 'GET' && req.resourceType() === 'document')
        return route.continue();
      return route.abort();
    });
    const page = await context.newPage();
    let serial = 0;
    async function check(window,label,values,reload = false) {
      if (reload) await Promise.all([
        window.waitForEvent('load',{timeout:5000}),
        window.getByRole('button',{name:'Neu laden'}).click()
      ]);
      else {
        const response = await window.goto(reader.url);
        assert.equal(response.status(),200);
      }
      await window.waitForFunction(() => document.querySelector('#db').textContent !== '…',
        null,{timeout:7000});
      assert.equal(await window.locator('header').textContent(),label+' #'+(++serial));
      assert.deepEqual(await window.locator('b').allTextContents(),values);
      // Loopback in Chrome gilt als sicherer Kontext, private HTTP-Adresse am iPhone ist offen.
      assert.deepEqual(await window.locator('span').allTextContents(),['JA','JA']);
      assert.equal(reader.count(),serial);
    }

    const all = ['OK','OK','OK'], empty = ['LEER','LEER','LEER'];
    await check(page,'SETZEN',all);
    await page.evaluate(async () => {
      localStorage.setItem('unrelated','keep');
      sessionStorage.setItem('unrelated','keep');
      await new Promise((resolve,reject) => {
        const req = indexedDB.open('unrelated',1);
        req.onupgradeneeded = () => req.result.createObjectStore('control');
        req.onsuccess = () => { req.result.close(); resolve(); };
        req.onerror = reject;
      });
    });
    await check(page,'LESEN',all,true);
    const next = await context.newPage();
    await check(next,'LESEN',['OK','LEER','OK']);
    await next.close();
    reader.remove();
    await check(page,'LÖSCHEN',empty,true);
    reader.verify();
    await check(page,'LESEN',empty,true);
    const control = await page.evaluate(async () => ({
      local:localStorage.getItem('unrelated'),
      session:sessionStorage.getItem('unrelated'),
      databases:(await indexedDB.databases()).map(db => db.name)
    }));
    assert.deepEqual(control,{local:'keep',session:'keep',databases:['unrelated']});
    await context.close();
    assert.equal(await reader.close(),'closed');
    await assert.rejects(request(reader.url),{code:'ECONNREFUSED'});
  });

test('HG09 Speicherleser · lokale Sitzungssteuerung und EOF schließen den Port',
  {timeout:15000},async t => {
    const child = spawn(process.execPath,[require.resolve('./hg09_storage_session.cjs'),host],
      {stdio:['pipe','pipe','pipe'],windowsHide:true});
    const exit = once(child,'close');
    t.after(async () => { if (child.exitCode === null) child.kill(); await exit; });
    const output = createInterface({input:child.stdout})[Symbol.asyncIterator]();
    let stderrBytes = 0;
    child.stderr.on('data',chunk => { stderrBytes += chunk.length; });
    const line = async () => (await output.next()).value;
    async function command(text,expected) {
      child.stdin.write(text+'\n');
      assert.equal(await line(),expected);
    }
    assert.equal(await line(),'BEREIT');
    await command('anzahl','ABRUFE 0');
    child.stdin.write('adresse\n');
    const url = await line();
    assert.ok(/^http:\/\/127\.0\.0\.1:[0-9]+\/[a-f0-9]{32}$/.test(url));
    expectDocument(await request(url),'SETZEN',1);
    await command('loeschen','LÖSCHEN VORBEREITET');
    await command('lesen','BEFEHL ABGEWIESEN');
    expectDocument(await request(url),'LÖSCHEN',2);
    await command('lesen','LESEN VORBEREITET');
    expectDocument(await request(url),'LESEN',3);
    await command('anzahl','ABRUFE 3');
    child.stdin.end();
    assert.equal(await line(),'ENDE aborted');
    assert.deepEqual(await exit,[0,null]);
    assert.equal(stderrBytes,0);
    await assert.rejects(request(url),{code:'ECONNREFUSED'});
  });

test('HG09 Speicherleser · Sitzungsende per lokalem Befehl',
  {timeout:15000},async t => {
    const child = spawn(process.execPath,[require.resolve('./hg09_storage_session.cjs'),host],
      {stdio:['pipe','pipe','pipe'],windowsHide:true});
    const exit = once(child,'close');
    t.after(async () => { if (child.exitCode === null) child.kill(); await exit; });
    const output = createInterface({input:child.stdout})[Symbol.asyncIterator]();
    assert.equal((await output.next()).value,'BEREIT');
    child.stdin.write('adresse\n');
    const url = (await output.next()).value;
    assert.ok(/^http:\/\/127\.0\.0\.1:[0-9]+\/[a-f0-9]{32}$/.test(url));
    child.stdin.write('ende\n');
    assert.equal((await output.next()).value,'ENDE closed');
    assert.deepEqual(await exit,[0,null]);
    await assert.rejects(request(url),{code:'ECONNREFUSED'});
  });
