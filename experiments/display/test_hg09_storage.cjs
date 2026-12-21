'use strict';
const assert = require('node:assert/strict');
const {chromium} = require('playwright');
const {storageHandler} = require('./hg09_storage_handler.cjs');

async function run() {
  const browser = await chromium.launch({channel:'chrome',headless:true});
  const origin = 'http://hg09.invalid';
  const path = '/'+require('node:crypto').randomBytes(16).toString('hex');
  const probe = storageHandler('hg09.invalid',path);
  function request(method,url,host='hg09.invalid') {
    const result = {status:200,headers:{}};
    probe.handle({method,url,headers:{host}},{
      setHeader(name,value){result.headers[name]=value;},
      writeHead(status){result.status=status;return this;},
      end(body){result.body=body;}
    });
    return result;
  }
  assert.equal(request('POST',path).status,405);
  assert.equal(request('GET',path+'?phase=remove').status,404);
  assert.equal(request('GET',path,'other.invalid').status,404);
  assert.equal(probe.count(),0);
  const all = ['OK','OK','OK'];
  const empty = ['LEER','LEER','LEER'];
  let blocked=0, checks=0;
  async function context() {
    const ctx = await browser.newContext({offline:true,serviceWorkers:'block',viewport:{width:360,height:120}});
    await ctx.route('**/*',route=>{
      const req = route.request();
      if (req.method()==='GET' && req.resourceType()==='document' &&
          ['http://hg09.invalid/test','http://hg09.invalid:8080/test','https://hg09.invalid/test'].includes(req.url()))
        // Für die Ursprungs-Gegenproben dieselbe Antwort unter geänderter Adresse einspielen.
        return route.fulfill(request('GET',path));
      blocked++;
      return route.abort();
    });
    return ctx;
  }
  async function check(page,label,values,host=origin) {
    if (page.url()===host+'/test') await Promise.all([
      page.waitForEvent('load',{timeout:5000}),page.getByRole('button',{name:'Neu laden'}).click()
    ]);
    else await page.goto(host+'/test');
    await page.waitForFunction(()=>document.querySelector('#db').textContent!=='…',null,{timeout:7000});
    assert.equal(await page.locator('header').textContent(),label+' #'+(++checks));
    assert.deepEqual(await page.locator('b').allTextContents(),values);
    const secure = host.startsWith('https:')?'JA':'NEIN';
    assert.deepEqual(await page.locator('span').allTextContents(),[secure,secure]);
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth &&
      document.documentElement.scrollHeight<=innerHeight));
  }
  try {
    const first = await context();
    const page = await first.newPage();
    await check(page,'SETZEN',all);
    await page.evaluate(()=>localStorage.setItem('unrelated','keep'));
    await check(page,'LESEN',all);
    const next = await first.newPage();
    await check(next,'LESEN',['OK','LEER','OK']);
    await check(next,'LESEN',empty,origin+':8080');
    await check(next,'LESEN',empty,'https://hg09.invalid');
    const isolated = await context();
    const fresh = await isolated.newPage();
    await check(fresh,'LESEN',empty);
    assert.equal(await fresh.evaluate(async()=> (await indexedDB.databases()).length),0);
    await fresh.addInitScript(()=>{
      for (const key of ['localStorage','sessionStorage','indexedDB'])
        Object.defineProperty(window,key,{get(){throw new Error('blocked');}});
    });
    await check(fresh,'LESEN',['FEHLER','FEHLER','FEHLER']);
    probe.remove();
    await check(page,'LÖSCHEN',empty);
    assert.equal(await page.evaluate(()=>localStorage.getItem('unrelated')),'keep');
    assert.equal(await page.evaluate(async()=> (await indexedDB.databases()).length),0);
    await check(page,'LÖSCHEN',empty);
    probe.verify();
    await check(page,'LESEN',empty);
    assert.equal(blocked,0);
    assert.equal(probe.count(),checks);
    console.log({checks,blocked,offline:true,device:false});
  } finally { await browser.close(); }
}
run().catch(error=>{console.error(error);process.exitCode=1;});
