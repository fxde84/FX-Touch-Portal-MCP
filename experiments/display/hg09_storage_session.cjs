'use strict';
const {createInterface} = require('node:readline');
const {startStorageReader} = require('./hg09_storage_reader.cjs');

async function run(args) {
  if (args.length !== 1) throw Error('usage');
  const abort = new AbortController();
  const interrupt = () => abort.abort();
  process.once('SIGINT',interrupt);
  process.once('SIGTERM',interrupt);
  const input = createInterface({input:process.stdin,terminal:false});
  input.once('close',interrupt);
  let reader;
  try {
    reader = await startStorageReader({host:args[0],signal:abort.signal});
    const finished = reader.closed.then(reason => {
      input.close();
      console.log('ENDE ' + reason);
    });
    console.log('BEREIT');
    for await (const line of input) {
      try {
        switch (line.trim()) {
          case 'adresse': console.log(reader.url); break;
          case 'anzahl': console.log('ABRUFE ' + reader.count()); break;
          case 'loeschen': reader.remove(); console.log('LÖSCHEN VORBEREITET'); break;
          case 'lesen': reader.verify(); console.log('LESEN VORBEREITET'); break;
          case 'ende': await reader.close(); await finished; return;
          default: console.log('UNGÜLTIGER BEFEHL');
        }
      } catch {
        console.log('BEFEHL ABGEWIESEN');
      }
    }
    await reader.close();
    await finished;
  } finally {
    if (reader) await reader.close();
    input.close();
    process.stdin.pause();
    process.removeListener('SIGINT',interrupt);
    process.removeListener('SIGTERM',interrupt);
  }
}

if (require.main === module) {
  run(process.argv.slice(2)).catch(() => {
    console.error('START ABGEWIESEN');
    process.exitCode = 1;
  });
}
