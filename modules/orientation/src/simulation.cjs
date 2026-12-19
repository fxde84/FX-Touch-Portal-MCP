'use strict'
// Eigenständige Simulation. Kein Gerätezugriff, kein Versand von Ereignissen.
const { z } = require('zod')
const source = 'simulation'
const device = z.enum(['phone', 'tablet'])
const screen = z.enum(['portrait', 'landscape', 'unknown'])
const page = z.enum(['hoch', 'quer', 'other'])
const seq = z.number().int().min(1).max(1000000)
const {ttlMs} = require('../../../apps/touch-portal-plugin/fxtest/orientation.cjs')
const definitions = {
  get_orientation: ['Letzte simulierte Bildschirmausrichtung eines Geräts lesen.',
    z.strictObject({ device })],
  simulate_orientation: ['Eine Messung oder Trennung im lokalen Modell einspielen.',
    z.strictObject({ device, screen, page, seq, connected: z.boolean() })],
  simulate_native_switch: ['Einmalig ein Wechselziel im Modell bestimmen. Kein Live-Befehl.',
    z.strictObject({ device, seq, page })]
}
const tools = Object.entries(definitions).map(([name,[description,schema]]) => ({
  name, description, inputSchema:z.toJSONSchema(schema),
  annotations:{ readOnlyHint:name === 'get_orientation', openWorldHint:false, destructiveHint:false }
}))

async function createService(now = () => performance.now()) {
  const states = new Map()
  function read(device) {
    const s = states.get(device)
    const reason = !s ? 'missing' : !s.connected ? 'disconnected' :
      now() - s.time > ttlMs ? 'expired' : s.screen === 'unknown' ? 'unknown' : null
    return { source, profile:'device.orientation', device, valid:!reason, reason,
      screen:reason ? 'unknown' : s.screen, seq:s?.seq ?? null }
  }
  function call(name, args) {
    const fail = error => ({ source, valid:false, error })
    if (!Object.hasOwn(definitions, name)) return fail('permission-denied')
    if (!definitions[name][1].safeParse(args).success) return fail('invalid-input')
    const old = states.get(args.device)
    if (name === 'get_orientation') return read(args.device)
    if (name === 'simulate_orientation') {
      if (old && args.seq <= old.seq) return fail('out-of-order')
      // Ein unveränderter Messwert auf der alten Seite quittiert keinen Seitenwechsel.
      const pending = args.connected && args.page !== 'other' && old?.pending &&
        args.page === old.page ? old.pending : null
      states.set(args.device, { ...args, time:now(), pending })
      return read(args.device)
    }
    const value = read(args.device)
    const hold = reason => ({ ...value, target:null, reason })
    if (!value.valid) return hold(value.reason)
    if (args.seq !== old.seq || args.page !== old.page) return hold('changed')
    if (args.page === 'other') return hold('outside')
    if (old.pending) return hold('awaiting-page')
    const target = old.screen === 'portrait' ? 'hoch' : 'quer'
    if (old.page === target) return hold('already-matched')
    old.pending = target
    return { ...value, target }
  }
  return { call, close:() => states.clear() }
}
module.exports = { source, tools, createService, ttlMs }
