'use strict'
// Testadapter zwischen echten Paketdaten und Modell. Kein Listener, kein Touch Portal.
const assert = require('node:assert/strict')
const { chromium } = require('playwright')
const { execFileSync } = require('node:child_process')
const { createService } = require('../src/simulation.cjs')
async function run() {
  const urls = JSON.parse(execFileSync(process.argv[2] || 'python', ['-B','test_pakete.py'],
    { cwd:__dirname, encoding:'utf8', windowsHide:true }))
  const browser = await chromium.launch({ channel:'chrome', headless:true })
  try {
    let requests = 0
    const context = await browser.newContext({ offline:true, javaScriptEnabled:false })
    await context.route('**/*', route=>{ requests++; return route.abort() })
    const web = await context.newPage()
    await web.goto(urls.web)
    const keys = web.locator('input')
    assert.equal(await keys.count(),8)
    await keys.nth(4).click()
    for (const [width,height] of [[390,844],[844,390],[390,844],[1280,656],[656,1280],[1280,656],[300,300]]) {
      await web.setViewportSize({ width, height })
      const boxes = await Promise.all(Array.from({ length:8 },(_,i)=>keys.nth(i).boundingBox()))
      assert.equal(new Set(boxes.map(b=>b.x)).size, width>height ? 4 : 2)
      assert.equal(new Set(boxes.map(b=>b.y)).size, width>height ? 2 : 4)
      assert.ok(boxes.every(b=>b.x>=0 && b.y>=0 && b.x+b.width<=width && b.y+b.height<=height))
      assert.ok(await keys.nth(4).isChecked())
    }
    await keys.nth(4).click()
    assert.equal(await keys.nth(4).isChecked(),false)
    const model = await createService()
    const sensors = await browser.newContext({ offline:true })
    await sensors.route('**/*', route=>{ requests++; return route.abort() })
    for (const device of ['phone','tablet']) {
      const field = await sensors.newPage()
      const cdp = await sensors.newCDPSession(field)
      let page = device === 'phone' ? 'hoch' : 'quer'
      await field.goto(urls[page])
      const sequence = device === 'phone' ? ['portrait','landscape','portrait'] : ['landscape','portrait','landscape']
      for (const [i,screen] of sequence.entries()) {
        // Das Messfeld ist absichtlich immer quer, auch bei aufrechtem Bildschirm.
        await cdp.send('Emulation.setDeviceMetricsOverride',{ width:300,height:100,mobile:true,
          deviceScaleFactor:1, screenOrientation:{ type:screen+'Primary',angle:screen==='portrait'?0:90 } })
        const output = field.locator('output')
        await field.waitForFunction(value=>document.querySelector('output').dataset.screen===value,
          screen,{ timeout:2500 })
        const sample = await output.getAttribute('data-screen')
        const input = { device,page,seq:i+1 }
        model.call('simulate_orientation',{ ...input,screen:sample,connected:true })
        assert.equal(model.call('get_orientation',{ device }).screen,screen)
        const { target } = model.call('simulate_native_switch',input)
        assert.equal(target,i===0 ? null : screen==='portrait' ? 'hoch' : 'quer')
        if (target) {
          page = target
          await field.goto(urls[page])
          assert.equal(await output.getAttribute('data-screen'),screen)
        }
      }
      await field.addInitScript(()=>Object.defineProperty(screen,'orientation',{ value:undefined }))
      await field.reload()
      assert.equal(await field.locator('output').getAttribute('data-screen'),'unknown')
    }
    assert.equal(requests,0)
    console.log('2 Archiv-Gegenproben, 7 Web-Raster ohne JS, 2 Gerätefolgen mit je 2 Modellwechseln, 2 fehlende Sensoren, 0 Netzabrufe')
  } finally { await browser.close() }
}
run().catch(error=>{ console.error(error); process.exitCode = 1 })
