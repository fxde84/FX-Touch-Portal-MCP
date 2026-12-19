'use strict';

const {z} = require('zod');
const {source, profile} = require('../../../apps/touch-portal-plugin/fxtest/orientation.cjs');
const {folder, readOrientation} = require('../../../apps/touch-portal-plugin/fxtest/core.cjs');

const input = z.strictObject({device:z.enum(['phone','tablet'])});
const tools = [{
  name:'get_orientation',
  description:'Letzte Drehmeldung von Touch Portal lesen. Nach drei Sekunden ist sie abgelaufen.',
  inputSchema:z.toJSONSchema(input),
  annotations:{readOnlyHint:true, openWorldHint:false, destructiveHint:false}
}];

const sequence = z.number().int().positive();
const common = {source:z.literal(source), profile:z.literal(profile), device:input.shape.device};
const output = z.union([
  z.strictObject({...common, valid:z.literal(true), reason:z.null(),
    screen:z.enum(['portrait','landscape']), seq:sequence}),
  z.strictObject({...common, valid:z.literal(false), reason:z.enum(['missing','unassigned']),
    screen:z.literal('unknown'), seq:z.null()}),
  z.strictObject({...common, valid:z.literal(false), reason:z.enum(['expired','unknown']),
    screen:z.literal('unknown'), seq:sequence})
]);

async function createService(read = (device, signal) => readOrientation(folder(), device, signal)) {
  const end = new AbortController();
  const fail = error => ({source, valid:false, error});
  async function call(name, args, abort) {
    if (name !== 'get_orientation') return fail('permission-denied');
    const parsed = input.safeParse(args);
    if (!parsed.success) return fail('invalid-input');
    const {device} = parsed.data;
    const signal = AbortSignal.any([end.signal, AbortSignal.timeout(1500), ...(abort ? [abort] : [])]);
    try {
      signal.throwIfAborted();
      const reply = await read(device, signal);
      signal.throwIfAborted();
      if (reply?.error === 'unknown') return fail('unsupported');
      const result = output.safeParse(reply);
      if (!result.success || result.data.device !== device) return fail('invalid-state');
      return result.data;
    } catch {
      return fail(end.signal.aborted || abort?.aborted ? 'cancelled' : 'bridge-offline');
    }
  }
  return {call, close:() => end.abort()};
}
module.exports = {source, tools, createService};
