'use strict';
try {
  require('./apps/mcp-server/index.cjs').start(process.argv.slice(2));
} catch {
  console.error('Ungültiger Start. Für die isolierte Prüfung --simulation verwenden.');
  process.exitCode = 1;
}
