'use strict';

// Namen ausschließlich im lokalen Dialog eingeben, nie als Befehlsargumente.
const fs = require('node:fs');
const {createInterface} = require('node:readline/promises');
const {folder, session, assignOrientation} = require('../../../apps/touch-portal-plugin/fxtest/core.cjs');

async function main() {
  if (process.argv.length !== 2 || !process.stdin.isTTY || !process.stdout.isTTY) {
    throw Error('local-terminal');
  }
  const dir = folder();
  const expected = JSON.parse(fs.readFileSync(session(dir)));
  const terminal = createInterface({input:process.stdin, output:process.stdout, historySize:0});
  try {
    console.log('Beide Instanznamen mit den Gerätekarten in Touch Portal abgleichen.');
    const phone = await terminal.question('Instance Name des iPhones > ');
    const tablet = await terminal.question('Instance Name des Tablets > ');
    const result = await assignOrientation(dir, phone, tablet, expected);
    if (result.assigned !== true) throw Error('assignment');
    console.log('Beide Geräte sind für diese Kopplung zugeordnet. Neue Drehmeldung abwarten.');
  } finally {
    terminal.close();
  }
}
main().catch(() => {
  console.error('Zuordnung fehlgeschlagen. Lokale Sitzung, Plug-in-Version und eindeutige Namen prüfen.');
  process.exitCode = 1;
});
