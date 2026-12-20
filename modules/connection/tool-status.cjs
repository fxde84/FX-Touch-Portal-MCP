'use strict';

const {z} = require('zod');
const {name:serverName} = require('../../package.json');

const nonempty = z.string().min(1).refine(value => value.trim() === value);
const catalogSchema = z.object({
  valid:z.literal(true),
  server:z.literal(serverName),
  source:nonempty,
  receivedAt:z.iso.datetime(),
  version:nonempty,
  mode:nonempty,
  connection:z.literal('untested'),
  tools:z.array(z.object({name:nonempty,readOnly:z.boolean()}))
}).refine(({tools}) => new Set(tools.map(tool => tool.name)).size === tools.length &&
  tools.some(tool => tool.name === 'get_capabilities' && tool.readOnly));

const probes = new Set(['get_status','run_connection_test']);

// evidence: {tool, response}, eine bereits erhaltene Antwort aus derselben Serversitzung.
// Der Aufrufer bindet die Sitzung und den konkreten Aufruf, einschließlich seiner Argumente.
// Quelle, Modus und Version werden verglichen, soweit die Antwort diese Felder liefert.
// access betrifft nur den ausgewerteten Aufruf, die Verbindung nur den beobachteten Stand.
// reason benennt das gemeldete Symptom. Die technische Ursache wird nicht abgeleitet.
// Die Auswertung startet keine Abfrage und prüft auch nicht die Aktualität.
function evaluateTool(capabilities, tool, evidence) {
  const parsed = catalogSchema.safeParse(capabilities);
  const result = {
    tool, source:null, mode:null, version:null,
    availability:'unknown', access:'unknown', connection:'unknown', reason:null
  };
  if (!parsed.success || !nonempty.safeParse(tool).success) return result;

  const catalog = parsed.data;
  result.source = catalog.source;
  result.mode = catalog.mode;
  result.version = catalog.version;
  result.availability = catalog.tools.some(entry => entry.name === tool) ? 'present' : 'missing';
  result.connection = 'untested';
  if (evidence === undefined) return result;

  const {tool:called, response} = evidence ?? {};
  if (!response || (called !== tool && !probes.has(called)) ||
      response.source !== catalog.source ||
      (response.mode !== undefined && response.mode !== catalog.mode) ||
      (response.version !== undefined && response.version !== catalog.version)) {
    result.connection = 'unknown';
    return result;
  }

  if (response.valid === false && response.error === 'permission-denied') {
    if (called === tool) {
      result.access = 'denied';
      result.reason = 'permission-denied';
    }
    return result;
  }

  const probe = probes.has(called) && catalog.tools.some(entry => entry.name === called);
  const status = probe && typeof response.paired === 'boolean' &&
    ['untested','passed','failed'].includes(response.roundtrip);
  // Live und Host bestätigen Erfolg ausdrücklich. Die Simulation lässt valid bei Erfolg weg.
  const validSuccess = Object.hasOwn(response,'valid') ? response.valid === true : catalog.mode === 'simulation';
  if (response.valid === false && (response.error === 'bridge-offline' ||
      (status && response.error === 'timeout'))) {
    result.connection = 'failed';
    result.reason = response.error;
  } else if (status && validSuccess && response.error === undefined && response.paired) {
    result.connection = 'paired';
    if (called === 'run_connection_test') {
      if (response.roundtrip === 'passed') result.connection = 'roundtrip-passed';
      if (response.roundtrip === 'failed') {
        result.connection = 'failed';
        result.reason = 'roundtrip-failed';
      }
    }
  } else {
    result.connection = 'unknown';
  }
  return result;
}

module.exports = {evaluateTool};
