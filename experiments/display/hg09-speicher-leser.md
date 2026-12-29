# HG09 · Temporary storage probe reader

[Deutsch](hg09-speicher-leser.de.md)

This reader adds a dedicated HTTP service to the [storage probe](hg09-speicher.md) using the existing document handler. The MCP host and the color and icon probe use separate services.

## Local checks

Run from the repository root.

```powershell
node --test experiments/display/test_hg09_storage_reader.cjs
node experiments/display/test_hg09_storage.cjs
```

The first test starts and closes isolated loopback instances. Chrome fetches the document via loopback and blocks all other page requests. The second test intercepts every browser request. Both use synthetic data. Chrome treats loopback as a secure context. Whether the iPhone WebView accepts and retains a marker over private HTTP needs a separate test.

## Binding and lifetime

| Address | Port |
|---|---|
| 127.0.0.1 | Assigned by the operating system for each test instance |
| Explicit IPv4 address in 10/8, 172.16/12 or 192.168/16 | 48180 |

The address must be available locally. Once ready, the host, port and random path stay fixed until shutdown. The service uses no wildcard address. It accepts only GET requests without a payload at the exact host and path. It creates no network share. The count includes accepted document requests from the PC itself. It cannot identify devices or prove what was displayed.

The maximum lifetime is 45 minutes. Expiry, cancellation or shutdown closes the listener and open connections. Phase control is available only in the local Node process.

## Local controls for an authorized test

Use the approved test plan and environment. Start the session with the designated local IPv4 address. For a separate loopback check, use this example.

```powershell
node experiments/display/hg09_storage_session.cjs 127.0.0.1
```

The session prints `BEREIT` and waits for input in the local terminal.

| Input | Purpose |
|---|---|
| `adresse` | Retrieve the local test address once |
| `anzahl` | Count accepted document requests |
| `loeschen` | Prepare the next document for cleanup |
| `lesen` | Switch to verification after an accepted cleanup request |
| `ende` | Close the session |

Use the address locally. Requests and changing markers are never logged. Close the separate control instance and start a fresh instance before the device test. The first valid document request consumes the write phase. Require `SETZEN #1` on the first visible display and read the fields after every phase change. A successful cleanup request only proves the reader served the document. Verify cleanup by observing `LÖSCHEN` and then `LESEN` with `LEER` in all previously usable stores.

Expiry, cancellation or unexpected session loss can leave a meaningless marker in the browser. Cleanup in an unreachable earlier window remains uncertain. Before normal shutdown, wait for the verification read, restore and check the original WebView address, then close the service and check the port.
