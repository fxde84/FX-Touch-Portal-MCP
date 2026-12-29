# FX Touch Portal MCP

[Deutsch](README.de.md)

[![Offline checks](https://github.com/fxde84/FX-Touch-Portal-MCP/actions/workflows/offline.yml/badge.svg?branch=main)](https://github.com/fxde84/FX-Touch-Portal-MCP/actions/workflows/offline.yml)

FX Touch Portal MCP exposes selected Touch Portal functions to a local Model Context Protocol (MCP) client. The client talks to the server over standard input and output (stdio). The plugin and test programs use local connections.

**Development version 0.5.0 by FXDE84.** Start with simulation to explore tools, error cases and background jobs without installing Touch Portal. Device tests cover specific setups. General page import and remote editor control are outside the current feature set.

## Quick start on Windows

Install Git, Node.js 24 and Python 3.12. The full browser test suite also needs Google Chrome.

```powershell
git clone https://github.com/fxde84/FX-Touch-Portal-MCP.git
cd FX-Touch-Portal-MCP
npm ci --ignore-scripts --no-audit --no-fund
node cli.cjs --simulation get_capabilities
node cli.cjs --simulation get_status
node cli.cjs --simulation run_connection_test
```

The simulated status reports `source: simulation` and `roundtrip: untested`. The connection test then performs a simulated round trip. A result of `paired: true` refers to the simulated peer.

## Configure an MCP client

Use the absolute path to your clone. The client starts Node directly. For clients that use JSON configuration, adapt this example.

```json
{
  "mcpServers": {
    "fx-touch-portal": {
      "command": "node",
      "args": ["C:/Projects/FX-Touch-Portal-MCP/mcp.cjs", "--simulation"]
    }
  }
}
```

| Startup option | Available functions | Device access |
|---|---|---|
| `--simulation` | Status, connection test, profiles, states and fixed test cases | None |
| `--fachmodule-simulation` | Tool assessment, synthetic page messages, package dependencies and connection test | None |
| `--jobs-simulation` | Queue, inspect and cancel test jobs | None |
| `--ausrichtung-simulation` | Model orientation messages and page changes | None |
| `--verbindungsstatus-live` | Read local r002 pairing and assess tool status | Local status check, device effects unverified |
| `--host-rundlauf` | Status and bounded test series with r002 | Local, active test triggers an event |
| `--live-rundlauf` | Time-limited test series with r002 | Local, active test triggers an event |
| `--ausrichtung-live` | Read the last r005 orientation message for phone or tablet | Local, device validation pending |

`get_capabilities` lists the tools offered by the running server. A client can restrict this selection further. Listing capabilities leaves installation and connection status untested.

### Read connection status

The read-only mode `--verbindungsstatus-live` exposes `get_capabilities`, `get_status` and `get_tool_status`. It requires a matching r002 reference installation. Validation so far used a simulated peer.

Call `get_status` with `{}` or `{"series":1}` to check local pairing. The limit is five calls per 60 seconds with at least five seconds between calls. Request each subsequent series explicitly. `get_tool_status` (for example `{"tool":"get_status"}`) reports the last observation in this server session with a timestamp in `evidence`. This passive assessment leaves `currentConnection` unknown. Use a fresh status call to measure the connection.

A Touch Portal profile without `events.dat` can still support a status check. The client checks file state, plugin references and the session before and after the health request. Round-trip tests require the event file.

### Try the simulation modules

Start `mcp.cjs` with `--fachmodule-simulation` as its sole argument. The three modules use fixed synthetic cases and run offline without Touch Portal Desktop.

| Werkzeug | Input |
|---|---|
| `get_capabilities` | `{}` |
| `get_status`, `run_connection_test` | `{}` |
| `get_tool_status` | e.g. `{"tool":"get_status"}` |
| `get_page_state` | `scenario` from `before-info`, `startup`, `assigned-change`, `unassigned-change`, `disconnected`, `reconnected` |
| `validate_page_package` | `scenario` from `matching`, `missing`, `foreign`, `unknown`, `invalid-raster` |

Tool assessment reports the available tools and the last explicitly requested synthetic connection test in this session. Page messages and package results are independent of that test. The package check runs Python with fixed arguments and its own temporary files. Set `FX_TP_PYTHON` in the MCP host environment to select an interpreter. The default is `python`.

## Development

```powershell
$env:FX_TP_PYTHON = (Get-Command python).Source
npm test
python -B scripts/gesamt.py
```

The full suite runs Node tests, archive comparisons, lab and browser checks, and isolated processes. It needs a Git clone and local loopback connections. A successful run writes `.build/gesamt.json`. Desktop and device checks run separately. The offline suite requires no installation or access to Discord or OBS.

[Project structure](docs/struktur.md) · [Architecture and test coverage](docs/architektur.md) · [Background jobs](docs/auftraege.md) · [Changelog](CHANGELOG.md) · [Roadmap](ROADMAP.md)
