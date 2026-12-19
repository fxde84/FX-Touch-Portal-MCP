'use strict'
const { chromium } = require('playwright')
const { execFileSync } = require('node:child_process')
const assert = require('node:assert/strict')

async function test() {
  const url = execFileSync(process.argv[2] || 'python',['-B','zustand_r003.py','--test-url'],
    { cwd:require('node:path').join(__dirname,'../pages'), encoding:'utf8', windowsHide:true }).trim()
  const browser = await chromium.launch({ channel:'chrome',headless:true })
  try {
    let calls = 0
    const context = await browser.newContext({ hasTouch:true, isMobile:true, offline:true,
      viewport:{ width:1280, height:540 } })
    await context.route('**/*', route=>{ calls++; return route.abort() })
    const page = await context.newPage()
    page.setDefaultTimeout(3000)
    const keys = page.locator('input')
    async function check(mode, selected, columns, tp) {
      assert.equal(await page.locator('strong').innerText(),'Web · '+mode)
      assert.equal(await page.locator('output').innerText(),'TP · '+tp)
      const state = await keys.evaluateAll(els=>els.map(el=>[el.checked,el.parentElement.offsetLeft]))
      assert.deepEqual(state.flatMap(([on],i)=>on?[i+1]:[]), selected)
      assert.equal(new Set(state.map(row=>row[1])).size, columns)
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth &&
        document.documentElement.scrollHeight <= innerHeight))
      console.log(mode, selected, columns, tp)
    }
    await page.goto(url)
    await check('flüchtig',[],4,'–')
    await keys.nth(4).tap()
    await page.setViewportSize({ width:656, height:1050 })
    await check('flüchtig',[5],2,'–')
    await page.reload()
    await check('flüchtig',[],2,'–')
    // Unabhängige Hypothese: Host ersetzt den URL-Platzhalter.
    for (const value of ['EIN','AUS','EINX']) {
      await page.goto(url.split('#')[0]+'#'+value)
      await page.reload()
      await check('flüchtig',[],2,value==='EINX'?'–':value)
    }
    // Nur synthetische Speicher. Kein echter Berechtigungsnachweis.
    for (const [type,mode] of [['localStorage','Lokal'],['sessionStorage','Sitzung']]) {
      await page.evaluate(t=>{window.name=JSON.stringify({type:t,items:{}})},type)
      if(type==='localStorage') await page.addInitScript(()=>{
        const store=JSON.parse(window.name)
        const save=()=>{window.name=JSON.stringify(store)}
        Object.defineProperty(window,store.type,{value:{
          getItem:k=>store.items[k] ?? null,
          setItem:(k,v)=>{store.items[k]=v;save()},
          removeItem:k=>{delete store.items[k];save()}
        }})
      })
      await page.goto(url)
      await page.reload()
      await check(mode,[],2,'–')
      await keys.nth(4).tap()
      await page.reload()
      await check(mode,[5],2,'–')
      await keys.nth(4).tap()
      await page.reload()
      await check(mode,[],2,'–')
    }
    assert.equal(calls,0)
  } finally { await browser.close() }
}
test().catch(error=>{ console.error(error); process.exitCode = 1 })
