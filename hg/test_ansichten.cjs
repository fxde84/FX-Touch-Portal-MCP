// HG09 · Isolierte CSS-Prüfung mit Playwright. Keine realen Geräte.
const assert = require('node:assert/strict')
const { chromium } = require('playwright')
const { execFileSync } = require('node:child_process')

async function run() {
  const [views, short] = JSON.parse(execFileSync(process.argv[2] || 'python', [
    '-B', '-c', 'import ansichten as a,json;print(json.dumps([{k:a.uri(k) for k in a.VIEWS},a.SHORT]))'
  ], { cwd: __dirname, windowsHide: true, encoding: 'utf8' }))
  const expected = {
    base: ['base', 'base'], 'a-color': ['color', 'base'], 'b-icon': ['base', 'icon'],
    cross: ['color', 'icon'], 'b-color': ['base', 'color'], 'a-icon': ['icon', 'base'],
    reverse: ['icon', 'color']
  }
  assert.deepEqual(Object.keys(views), Object.keys(expected))
  const browser = await chromium.launch({ channel: 'chrome', headless: true })
  try {
    const context = await browser.newContext({ offline: true, javaScriptEnabled: false })
    const page = await context.newPage()
    let requests = 0
    await page.route('**/*', route => { requests++; return route.abort() })
    let checks = 0
    for (const [step, url] of Object.entries(views)) {
      assert.match(url, /^data:text\/html;base64,[a-zA-Z0-9+/=]+$/)
      const source = Buffer.from(url.split(',')[1], 'base64').toString('ascii')
      assert.doesNotMatch(source, /<script|@import|url\(|href=|src=|https?:|onclick/i)
      for (const [i, id] of ['a','b'].entries()) {
        // Chromium unterstützt die iOS-Eigenschaft nicht. Zweig A explizit erzwingen.
        const test = i === 0 ? source.replace('-webkit-touch-callout:none','display:flex') : source
        await page.setViewportSize(i === 0 ? { width: 360, height: 120 } : { width: 790, height: 265 })
        await page.goto('data:text/html;base64,' + Buffer.from(test).toString('base64'))
        const state = await page.evaluate(() => {
          const visible = [...document.querySelectorAll('main')].filter(e => e.offsetWidth)
          const m = visible[0]
          const icon = getComputedStyle(m.querySelector('i'))
          return [visible.length, m.id, m.innerText.trim(), getComputedStyle(m.firstChild).backgroundColor,
            icon.borderTopWidth === '0px' && icon.backgroundImage.includes('linear-gradient'),
            document.documentElement.scrollWidth <= innerWidth, document.documentElement.scrollHeight <= innerHeight]
        })
        const v = expected[step][i]
        assert.deepEqual(state, [1, id, id.toUpperCase(), v === 'color' ? 'rgb(0, 127, 105)' : 'rgb(39, 102, 199)',
          v === 'icon', true, true])
        checks++
      }
    }
    assert.equal(short, 'data:text/html,%3Cbody%20bgcolor%3Dorange%3E%3Ch1%3EOK')
    await page.goto(short)
    assert.deepEqual(await page.evaluate(() => [document.body.innerText,
      getComputedStyle(document.body).backgroundColor]), ['OK','rgb(255, 165, 0)'])
    assert.equal(requests, 0)
    console.log(JSON.stringify({ checks, shortProbe: true, requests, simulatedA: true, nativeDevice: false }))
  } finally {
    await browser.close()
  }
}
run().catch(error => { console.error(error); process.exitCode = 1 })
