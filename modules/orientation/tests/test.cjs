'use strict'
const assert = require('node:assert/strict')
const { join } = require('node:path')
const { Client } = require('@modelcontextprotocol/client')
const { StdioClientTransport } = require('@modelcontextprotocol/client/stdio')
const { createService, ttlMs } = require('../src/simulation.cjs')

async function test() {
  const client = new Client({ name:'fx-rotation-test', version:'0.1.0' })
  await client.connect(new StdioClientTransport({
    command:process.execPath, args:[join(__dirname, '../../..', 'mcp.cjs'), '--ausrichtung-simulation'],
    stderr:'pipe'
  }), { timeout:5000 })
  let n = 0
  const model = await createService(() => 0)
  async function call(name, args) {
    const reply = (await client.callTool({ name, arguments:args })).structuredContent
    assert.deepEqual(reply, model.call(name, args))
    n++
    return reply
  }
  const read = device => call('get_orientation', { device })
  const put = (seq, screen, page, device='phone', connected=true) =>
    call('simulate_orientation', { device, screen, page, seq, connected })
  const go = (seq, page, device='phone') => call('simulate_native_switch', { device, seq, page })
  try {
    assert.deepEqual((await client.listTools()).tools.map(t=>t.name),
      ['get_orientation','simulate_orientation','simulate_native_switch','get_capabilities'])
    assert.equal((await read('phone')).reason, 'missing')
    assert.equal((await put(1,'portrait','hoch')).valid, true)
    assert.equal((await put(1,'landscape','quer','tablet')).valid, true)
    assert.equal((await go(1,'hoch')).reason, 'already-matched')
    assert.equal((await read('tablet')).screen, 'landscape')
    assert.equal((await read('phone')).screen, 'portrait')
    await put(2,'landscape','hoch')
    assert.equal((await go(1,'hoch')).reason,'changed')
    assert.equal((await go(2,'quer')).reason,'changed')
    assert.equal((await go(2,'hoch')).target, 'quer')
    assert.equal((await go(2,'hoch')).reason, 'awaiting-page')
    await put(3,'landscape','hoch')
    assert.equal((await go(3,'hoch')).target,null)
    await put(4,'landscape','quer')
    assert.equal((await go(4,'quer')).reason, 'already-matched')
    await put(5,'portrait','quer')
    assert.equal((await go(5,'quer')).target,'hoch')
    assert.equal((await put(4,'portrait','hoch')).error,'out-of-order')
    await put(6,'unknown','hoch')
    assert.equal((await go(6,'hoch')).reason, 'unknown')
    await put(7,'portrait','other')
    assert.equal((await go(7,'other')).reason,'outside')
    await put(8,'landscape','hoch','phone',false)
    assert.equal((await go(8,'hoch')).reason, 'disconnected')
    assert.equal((await read('phone')).screen,'unknown')
    assert.equal((await go(1,'quer','tablet')).reason,'already-matched')
    assert.equal((await put(2,'portrait','quer','tablet')).valid,true)
    assert.equal((await go(2,'quer','tablet')).target,'hoch')
    assert.equal((await read('other')).error,'invalid-input')
    assert.equal((await put(9,'wide','hoch')).error,'invalid-input')
    assert.equal((await call('get_orientation',{ device:'phone', url:'blocked' })).error,'invalid-input')
    assert.equal((await call('trigger_action',{})).error,'permission-denied')
    let time = 0
    const clock = await createService(()=>time)
    const input = { device:'phone', page:'hoch', seq:1 }
    clock.call('simulate_orientation',{ ...input, screen:'landscape', connected:true })
    time = ttlMs + 1
    assert.equal(clock.call('simulate_native_switch',input).reason,'expired')
    assert.equal(clock.call('get_orientation',{ device:'phone' }).screen,'unknown')
    console.log(n, 'MCP-Vergleiche bestanden, Ablauf mit Testuhr geprüft')
  } finally { await client.close() }
}
test().catch(error=>{ console.error(error); process.exitCode = 1 })
