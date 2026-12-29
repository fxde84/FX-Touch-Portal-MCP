# Project structure

[Deutsch](struktur.de.md)

## Where changes belong

| Area | Contents and entry points |
|---|---|
| [apps](../apps) | MCP server and CLI startup logic, Touch Portal plugin sources. Public entry points `mcp.cjs` and `cli.cjs` stay at the root. |
| [packages](../packages) | Stdio transport, tool catalog and local r002 client |
| [modules](../modules) | Connection checks, job management and [screen orientation](../modules/orientation/README.md) |
| [integrations](../integrations) | Fixed checks for Discord, media and OBS. Registration in [simulation/registry.cjs](../simulation/registry.cjs). |
| [simulation](../simulation) | Synthetic peer, profile selection, reports and general simulation service |
| [experiments](../experiments) | Focus and round trips in `background`, display and WebView in `display`, hold tests in `hold-signals`, editor and page models in `page-lab` |
| [tests](../tests) | Shared contract, transport and integration tests. Module-specific tests live alongside their code. |
| [tools/verification](../tools/verification) | Package building, comparison and isolated checks. [scripts/gesamt.py](../scripts/gesamt.py) runs the full suite. |
| [references](../references) | Historical r002 and r003 sources with original internal paths. Selected comparison data lives in `evidence/`. |
| [docs](.) | Current software documentation and test coverage |

## Files and checks

- Keep new sources and tests with the responsible module. Preserve established files and reference values for new revisions.
- Build outputs go under `.build/` in separate `orientation/`, `display/`, `hold-signals/` and `page-lab/` folders. Keep original exports, local configuration and backups outside versioned sources and the build directory.
- Run `npm ci --ignore-scripts --no-audit --no-fund` at the root of each working copy. Run targeted tests first, then `python -B scripts/gesamt.py` before integration. The lab copies Git-tracked sources into a temporary environment. Stage new files explicitly before the full suite.
- The suite covers [tool status](../modules/connection/tool-status.cjs), the [page message model](../experiments/background/seitenstand/README.md) and [package dependencies](../experiments/page-lab/abhaengigkeiten/README.md). A shared offline check exercises their contracts and limits with the simulated MCP server.
- For an additional PC comparison run `python -B tools/verification/pc-pruefung.py --check`. Exact archive comparison requires the historical Windows Node path and matching runtime. Run `node tools/verification/dauerlauf.cjs --simulation` separately for the 12-minute test. Avoid concurrent simulations in the same working copy.
- Each working copy has its own dependencies and build directory. Local Touch Portal installations and attached devices are shared. Run tests that affect the installation sequentially.

## Test and experiment guides

- [API 10 page state](../experiments/background/seitenstand/README.md)
- [iPhone WebView storage](../experiments/display/hg09-speicher.md)
- [Temporary storage reader](../experiments/display/hg09-speicher-leser.md)
- [Page package dependencies](../experiments/page-lab/abhaengigkeiten/README.md)
- [Windows editor comparison](../experiments/page-lab/abhaengigkeiten/editorvergleich/README.md)
- [Screen orientation](../modules/orientation/README.md)
- [Rotation events](../modules/orientation/events/README.md)
