// Offline mit Playwright und Chrome. Keine Verbindung zu Touch Portal.
const assert = require('node:assert/strict')
const { readFileSync } = require('node:fs')
const { join } = require('node:path')
const { chromium } = require('playwright')

async function run() {
  const url = 'data:text/html;base64,' + readFileSync(join(__dirname, 'ausrichtung.html')).toString('base64')
  const browser = await chromium.launch({ channel: 'chrome', headless: true })
  try {
    const context = await browser.newContext({ offline: true })
    const page = await context.newPage()
    const client = await context.newCDPSession(page)
    async function einstellen(width, height, type, angle) {
      await client.send('Emulation.setDeviceMetricsOverride', {
        width, height, mobile: true, deviceScaleFactor: 1, screenOrientation: { type, angle }
      })
    }
    async function pruefen(schirm, feld, wechsel) {
      await page.waitForFunction(([s, f, w]) =>
        document.querySelector('#schirm').textContent === s &&
        getComputedStyle(document.querySelector('#feld'), '::after').content === JSON.stringify(f) &&
        document.querySelector('#wechsel').textContent === w,
        [schirm, feld, wechsel], { timeout: 2500 })
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth &&
        document.documentElement.scrollHeight <= innerHeight), true)
      console.log(schirm, feld, wechsel)
    }
    await einstellen(390, 844, 'portraitPrimary', 0)
    await page.goto(url)
    await pruefen('Hoch', 'Hoch', '0')
    await einstellen(360, 120, 'portraitPrimary', 0)
    await pruefen('Hoch', 'Quer', '0')
    await einstellen(360, 120, 'landscapePrimary', 90)
    await pruefen('Quer', 'Quer', '1')
    await einstellen(360, 360, 'landscapeSecondary', 270)
    await pruefen('Quer', 'Quadrat', '1')
    await einstellen(390, 844, 'portraitPrimary', 0)
    await pruefen('Hoch', 'Hoch', '2')
    await page.addInitScript(() => Object.defineProperty(screen, 'orientation', { value: undefined }))
    await page.reload()
    await pruefen('Unbekannt', 'Hoch', '–')
    await client.send('Emulation.setScriptExecutionDisabled', { value: true })
    await page.reload()
    await client.send('Emulation.setScriptExecutionDisabled', { value: false })
    await pruefen('Kein Skript', 'Hoch', '–')
  } finally {
    await browser.close()
  }
}
run().catch(error => { console.error(error); process.exitCode = 1 })
