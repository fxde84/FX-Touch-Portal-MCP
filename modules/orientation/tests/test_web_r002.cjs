'use strict'
const { chromium } = require('playwright')
const { execFileSync } = require('node:child_process')
const assert = require('node:assert/strict')

async function test() {
  const url = execFileSync(process.argv[2] || 'python',['-B','webprobe_r002.py','--test-url'],
    { cwd:require('node:path').join(__dirname,'../pages'), encoding:'utf8', windowsHide:true }).trim()
  const browser = await chromium.launch({ channel:'chrome',headless:true })
  try {
    let calls = 0
    const context = await browser.newContext({ hasTouch:true, isMobile:true, offline:true,
      viewport:{ width:1280, height:656 } })
    await context.route('**/*', route=>{ calls++; return route.abort() })
    const page = await context.newPage()
    const keys = page.locator('input')
    async function check(mode, selected, columns) {
      const header = await page.locator('strong').innerText()
      assert.equal(header.split(' · ')[1],mode)
      const state = await keys.evaluateAll(els=>els.map(el=>[el.checked,el.parentElement.offsetLeft]))
      assert.deepEqual(state.flatMap(([on],i)=>on?[i+1]:[]), selected)
      assert.equal(new Set(state.map(row=>row[1])).size, columns)
      console.log(mode, selected, columns)
      return header
    }
    await page.goto(url)
    const start = await check('Start',[],4)
    await keys.nth(4).tap()
    await page.setViewportSize({ width:656, height:1280 })
    assert.equal(await check('Start',[5],2),start)
    await page.setViewportSize({ width:1280, height:656 })
    assert.equal(await check('Start',[5],4),start)
    await page.reload()
    await check('URL',[5],4)
    await page.goto(url)
    await check('Fenster',[5],4)
    await keys.nth(0).tap()
    await keys.nth(7).tap()
    await page.reload()
    await check('URL',[1,5,8],4)
    for (const i of [0,4,7]) await keys.nth(i).tap()
    await page.reload()
    await check('URL',[],4)
    await page.evaluate(()=>{ window.name = 'reserved' })
    await page.goto(url + '#fxrot2-1111111x')
    // Ein reiner Fragmentwechsel erzeugt kein neues Dokument.
    await page.reload()
    await check('Start',[],4)
    await keys.nth(4).tap()
    assert.equal(await page.evaluate(()=>window.name),'reserved')
    const fresh = await context.newPage()
    await fresh.goto(url)
    assert.equal(await fresh.locator('input:checked').count(),0)
    assert.equal(calls,0)
    console.log('Frisches Fenster ohne Auswahl, fremder Name erhalten, keine Netzabrufe')
  } finally { await browser.close() }
}
test().catch(error=>{ console.error(error); process.exitCode = 1 })
