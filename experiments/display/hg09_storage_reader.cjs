'use strict';
const {createServer} = require('node:http');
const {isIPv4} = require('node:net');
const {randomBytes} = require('node:crypto');
const {once} = require('node:events');
const {storageHandler} = require('./hg09_storage_handler.cjs');

const maxLifetimeMs = 45 * 60 * 1000;

function bindingPort(host) {
  if (typeof host !== 'string' || !isIPv4(host)) throw Error('invalid-host');
  if (host === '127.0.0.1') return 0;
  const [a,b] = host.split('.').map(Number);
  if (a === 10 || (a === 172 && b >= 16 && b <= 31) || (a === 192 && b === 168))
    return 48180;
  throw Error('invalid-host');
}

// Eine eigene Instanz je Versuch. Phasen und Lebensdauer kontrolliert nur der Aufrufer.
async function startStorageReader({host, lifetimeMs = maxLifetimeMs, signal} = {}) {
  const port = bindingPort(host);
  if (!Number.isInteger(lifetimeMs) || lifetimeMs < 1 || lifetimeMs > maxLifetimeMs)
    throw Error('invalid-lifetime');
  if (signal !== undefined && !(signal instanceof AbortSignal)) throw Error('invalid-signal');
  if (signal?.aborted) throw Error('cancelled');

  const route = '/' + randomBytes(16).toString('hex');
  const sockets = new Set();
  let probe, timer, deadline, removalCount;
  let stopping = false;
  let finish;
  const closed = new Promise(resolve => { finish = resolve; });

  const server = createServer({
    maxHeaderSize: 8192,
    headersTimeout: 5000,
    requestTimeout: 5000,
    connectionsCheckingInterval: 1000
  }, (req,res) => {
    res.setHeader('Connection','close');
    res.setHeader('Cache-Control','no-store');
    if (!probe || stopping || performance.now() >= deadline) {
      res.writeHead(503).end();
      if (probe) void stop('expired');
      return;
    }
    if (req.headersDistinct.host?.length !== 1) {
      res.writeHead(400).end();
      return;
    }
    // Ein GET mit Nutzdaten ist keine Anzeigeabfrage.
    if (req.headers['transfer-encoding'] ||
        (req.headers['content-length'] !== undefined && req.headers['content-length'] !== '0')) {
      res.writeHead(400).end();
      return;
    }
    probe.handle(req,res);
  });
  server.maxConnections = 6;
  server.setTimeout(5000, socket => socket.destroy());
  server.on('connection', socket => {
    if (stopping) {
      socket.destroy();
      return;
    }
    sockets.add(socket);
    socket.once('close', () => sockets.delete(socket));
  });
  server.on('clientError', (_error,socket) => socket.destroy());
  server.on('upgrade', (_req,socket) => socket.destroy());
  server.on('connect', (_req,socket) => socket.destroy());
  server.on('checkContinue', (_req,res) => res.writeHead(417,{'Connection':'close'}).end());
  server.on('checkExpectation', (_req,res) => res.writeHead(417,{'Connection':'close'}).end());

  function onAbort() { void stop('aborted'); }

  function stop(reason) {
    if (stopping) return closed;
    stopping = true;
    clearTimeout(timer);
    signal?.removeEventListener('abort',onAbort);
    server.close(() => finish(reason));
    for (const socket of sockets) socket.destroy();
    return closed;
  }

  function assertOpen() {
    if (!stopping && performance.now() >= deadline) void stop('expired');
    if (stopping) throw Error('reader-closed');
  }

  try {
    const listening = once(server,'listening');
    server.listen({host,port,exclusive:true});
    await listening;
  } catch {
    await stop('bind-failed');
    throw Error('bind-failed');
  }

  server.on('error', () => { void stop('server-error'); });
  const authority = host + ':' + server.address().port;
  probe = storageHandler(authority,route);
  deadline = performance.now() + lifetimeMs;
  timer = setTimeout(() => { void stop('expired'); },lifetimeMs);
  signal?.addEventListener('abort',onAbort,{once:true});
  if (signal?.aborted) {
    await stop('aborted');
    throw Error('cancelled');
  }

  return {
    url: 'http://' + authority + route,
    count: probe.count,
    remove() {
      assertOpen();
      probe.remove();
      removalCount = probe.count();
    },
    verify() {
      assertOpen();
      if (removalCount === undefined || probe.count() <= removalCount)
        throw Error('cleanup-not-served');
      probe.verify();
      removalCount = undefined;
    },
    close() { return stop('closed'); },
    closed
  };
}

module.exports = {startStorageReader,maxLifetimeMs,bindingPort};
