# Changelog

[Deutsch](CHANGELOG.de.md)

## Unreleased

- Added `dispatch` to live r002 connection tests to distinguish a prevented ping, an uncertain outcome and a confirmed round trip.

- Documented the r002 desktop round trip and the separate offline transport and cleanup checks.

- Added `--fachmodule-simulation` for tool status, synthetic page changes and page package checks.
- Added read-only r002 connection status, including profiles without `events.dat`.
- Added offline checks for editor exports, missing value definitions, page observations and temporary WebView storage.
- Added English and German documentation. English is the default.

## 0.5.0 · Development version

- Organized sources by application, module and integration. Generators now use separate build directories.
- Moved the local client out of the background experiment. Plugin archive paths and both public entry points are unchanged.
- Shared the MCP transport between the server and page labs.
- Separated status checks from active connection tests. Removed the `roundtrip` input.
- Listed tools by mode and added an isolated job queue for simulation tests.
- Separated reference sources and archive reports for r003 and r005.
- Added automated Windows checks for the main branch, development branches and pull requests.
