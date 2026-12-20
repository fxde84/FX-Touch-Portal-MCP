'use strict';

const childProcess = require('node:child_process');
const fs = require('node:fs/promises');
const path = require('node:path');
const {isDeepStrictEqual} = require('node:util');
const expected = require('./soll.json');

const ENTRY = path.join(__dirname, 'mcp_szenario.py');
const SCRATCH = path.resolve(__dirname, '../../../.build/page-lab');
const TIMEOUT_MS = 10_000;
const MAX_OUTPUT = 16_384;
const scenarios = Object.freeze(['matching', 'missing', 'foreign', 'unknown', 'invalid-raster']);

const tool = {
  name: 'validate_page_package',
  description: 'Prüft ein festes synthetisches Touch-Portal-Seitenpaket und dessen globales Ereignis offline.',
  inputSchema: {
    type: 'object',
    properties: {scenario: {type: 'string', enum: scenarios}},
    required: ['scenario'],
    additionalProperties: false
  },
  annotations: {readOnlyHint: true, destructiveHint: false, openWorldHint: false}
};

const fail = error => ({valid: false, error});
const eventName = expected.ereignis.name;
const missingEvent = 'Ereignis fehlt: ' + eventName;
const reports = {
  matching: {status: 'passend', ereignisse: [eventName], abweichungen: []},
  missing: {status: 'fehlend', ereignisse: [], abweichungen: [missingEvent]},
  foreign: {
    status: 'fremd', ereignisse: ['FX Fremd Drehung'],
    abweichungen: [
      missingEvent,
      'Ereignis unerwartet: FX Fremd Drehung',
      "Ereignisname: erwartet 'FX S01 Drehung je Instanz', gefunden 'FX Fremd Drehung'",
      "Moduswert: erwartet '${value:_fx_s01_modus}', gefunden '${value:_fx_fremd_modus}'",
      "Orientation 1 Seitenziel: erwartet '\\\\FX S01 Hoch.tml', gefunden '\\\\FX Fremd Hoch.tml'",
      "Orientation 2 Seitenziel: erwartet '\\\\FX S01 Quer.tml', gefunden '\\\\FX Fremd Quer.tml'"
    ]
  },
  unknown: {
    status: 'unbekannt', ereignisse: [], abweichungen: [],
    hinweis: 'Keine Sollvorgabe für globale Ereignisse'
  }
};

function decode(chunks, scenario) {
  let result;
  try {
    result = JSON.parse(Buffer.concat(chunks).toString('utf8'));
  } catch {
    return fail('package-check-failed');
  }
  // Nur die festen synthetischen Inhalte dürfen die Prozessgrenze passieren.
  // Auch eine gültige JSON-Antwort mit fremden Feldern oder Pfaden wird verworfen.
  const allowed = scenario === 'invalid-raster' ? fail('invalid-package') : {
    valid: true,
    scenario,
    report: {seiten: expected.seiten, werte: expected.werte, ...reports[scenario]}
  };
  return isDeepStrictEqual(result, allowed) ? result : fail('package-check-failed');
}

function execute(folder, scenario, signal) {
  return new Promise(resolve => {
    let child;
    try {
      child = childProcess.spawn(process.env.FX_TP_PYTHON || 'python',
        ['-I', '-B', ENTRY, scenario], {
          cwd: folder, shell: false, windowsHide: true,
          stdio: ['ignore', 'pipe', 'pipe']
        });
    } catch {
      resolve(fail('package-check-failed'));
      return;
    }

    let stopped, total = 0, stderr = false;
    const chunks = [];
    function stop(error) {
      if (stopped) return;
      stopped = error;
      // Das Kind führt den Python-Einstieg direkt und ohne weitere Prozesse aus.
      try { child.kill('SIGKILL'); } catch { /* Auf das Prozessende warten. */ }
    }
    function receive(chunk, isStderr) {
      if (stopped) return;
      total += chunk.length;
      if (total > MAX_OUTPUT) {
        stop('limit');
        return;
      }
      if (isStderr) stderr = true;
      else chunks.push(chunk);
    }
    const abort = () => stop('cancelled');
    const timer = setTimeout(() => stop('timeout'), TIMEOUT_MS);
    child.stdout.on('data', chunk => receive(chunk, false));
    child.stderr.on('data', chunk => receive(chunk, true));
    child.stdout.on('error', () => stop('package-check-failed'));
    child.stderr.on('error', () => stop('package-check-failed'));
    child.on('error', () => { stopped ??= 'package-check-failed'; });
    child.once('close', (code, exitSignal) => {
      clearTimeout(timer);
      signal?.removeEventListener('abort', abort);
      if (stopped) resolve(fail(stopped));
      else if (code !== 0 || exitSignal || stderr) resolve(fail('package-check-failed'));
      else resolve(decode(chunks, scenario));
    });
    signal?.addEventListener('abort', abort, {once: true});
    if (signal?.aborted) abort();
  });
}

let active = false;

async function call(args, signal) {
  if (!args || typeof args !== 'object' ||
      ![Object.prototype, null].includes(Object.getPrototypeOf(args)) ||
      Reflect.ownKeys(args).length !== 1) return fail('invalid-input');
  const scenario = Object.getOwnPropertyDescriptor(args, 'scenario')?.value;
  if (!scenarios.includes(scenario)) return fail('invalid-input');
  if (signal?.aborted) return fail('cancelled');
  if (active) return fail('busy');
  active = true;

  let folder, result;
  try {
    for (const dir of [path.dirname(SCRATCH), SCRATCH]) {
      await fs.mkdir(dir, {recursive: true});
      if (!(await fs.lstat(dir)).isDirectory()) return fail('package-check-failed');
    }
    folder = await fs.mkdtemp(path.join(SCRATCH, 's02-'));
    result = signal?.aborted ? fail('cancelled') : await execute(folder, scenario, signal);
  } catch {
    result = fail('package-check-failed');
  } finally {
    if (folder) {
      try {
        // Nur das von diesem Aufruf erzeugte Verzeichnis entfernen.
        await fs.rm(folder, {recursive: true, force: true, maxRetries: 3, retryDelay: 100});
      } catch {
        result = fail('package-check-failed');
      }
    }
    active = false;
  }
  return signal?.aborted ? fail('cancelled') : result;
}

module.exports = {tool, call};
