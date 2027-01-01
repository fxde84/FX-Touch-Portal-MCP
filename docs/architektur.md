# Architecture and test coverage

[Deutsch](architektur.de.md)

## From tool call to peer

1. The client starts [mcp.cjs](../mcp.cjs) with exactly one mode. The [mode selector](../apps/mcp-server/index.cjs) determines which modules are available. Starting without a mode fails.
2. [stdio](../packages/protocol/stdio.cjs) handles tool listing, calls, cancellation and process shutdown. Both page labs use the same transport with their own simulations.
3. Each [module](../modules) validates its fixed input fields. Simulation accepts registered adapters and named tests only. The [CLI](../apps/cli/index.cjs) uses general simulation exclusively.
4. The [connection service](../modules/connection/service.cjs) uses the local r002 check. The [local client](../packages/bridge/client.cjs) validates the session and reference files. The [package builder](../tools/verification/pruefen.py) uses [plugin sources](../apps/touch-portal-plugin) and preserves the internal `fxtest/` path, component ID and profile contracts.

## Simulation modules

The `--fachmodule-simulation` mode uses a dedicated [service](../modules/fachmodule/service.cjs) and the shared tool catalog. `get_capabilities` only lists tools. The simulated connection service opens on `get_status` or `run_connection_test`. The server stores the last observed test per session. `get_tool_status` evaluates the actual catalog with [evaluateTool](../modules/connection/tool-status.cjs) and reports the result in `assessment`. The `evidence` field contains the name and receipt time of the last test or `null`. The timestamp describes a past observation.

Results carry `source: simulation`, `mode: fachmodule-simulation` and `receivedAt`. A successful connection test explicitly sets `valid: true`. Page messages and package results leave the observed connection test unchanged.

- [Page messages](../experiments/background/seitenstand/mcp.cjs) use a fresh model for each of six scenarios. Editor contents and the visible device display remain unknown.
- [Package dependencies](../experiments/page-lab/abhaengigkeiten/mcp.cjs) use five synthetic scenarios and a local Python interpreter. Execution is limited to ten seconds and 16 KiB of process output. Completion and cancellation clean up temporary files. Tool arguments specify only the scenario.
- A busy service rejects further executions with `busy` while the tool catalog remains readable. Cancellation or server shutdown ends running tasks and releases the peer.

## Read-only connection status

The [service](../modules/connection/read-status.cjs) for `--verbindungsstatus-live` uses the r002 host service with the fixed `health` profile. Only `get_status` starts a status check. The service inherits bounded response fields, error codes and series limits. The local client checks reference files and sessions. The r002 contract specifies `manifest: 2` and `api: 10`. The actual desktop SDK version remains unverified. A connection error stops further checks in the running service.

Before and after every query, the health client checks three r002 reference files, the session and the event file state. It hashes regular files with SHA-256, including empty files. A missing `events.dat` in an existing profile directory is a distinct valid baseline. Access errors, invalid file types and state changes cause connection errors. The binding fingerprint across series in a server session includes the file state and session. A new session can accept a new valid baseline. Changes fully reversed between observations are undetectable. Round trips still require the event file.

`get_tool_status` uses the actual tool catalog and the last response observed in this session. `assessment.connection` describes that observation, with timestamp and `scope: historical` in `evidence`. Without a fresh query, `currentConnection` remains unknown. A failed status check replaces a previous success. Idle time, input rejection, rate limiting and tool discovery trigger no measurement. Pairing responses confirm the local bridge. Device effects require separate checks.

## Compatibility

| Component | Version | Meaning |
|---|---|---|
| Server and CLI | 0.5.0 | Version in package.json |
| Local round trip | r002, manifest 2, API 10 | Requires the exact reference installation, configured event and active session |
| Comparison archive | r003 | Historical sources in [references/r003](../references/r003) |
| Simulation model | r004 | Synthetic data for the previous profile model |
| Orientation archive | r005, manifest 3, API 10 | Additional orientation action tested in isolation |

Packages share a plugin ID. Switching packages can replace an existing setup. The suite never installs archives automatically. References contain Windows launch commands. A different Node path can change the package hash. The report lists the r002 comparison separately.

## Upgrading from 0.4.0

- `get_status({})` reads pairing status. The former `roundtrip` field is rejected.
- `run_connection_test({})` triggers the “FX Rundlauf” event in r002 mode. Configure separate permissions.
  In both live modes, `dispatch` describes this call. `not-sent` means the ping stopped before the socket write or r002 explicitly rejected it as busy before triggering the event. `unknown` means the write was attempted without a verified reply, including a lost or late reply or a failed follow-up check. Do not retry an uncertain call. `confirmed` requires a matching reply within the deadline and successful follow-up checks. It confirms the round trip, not the number of event executions.
- In host mode both calls accept optional `series`, starting at 1. Both tools share the limit of five calls per 60 seconds and a five-second pause after each response.
- Restart the MCP process after switching. For read-only integration, allow only `get_capabilities` and `get_status`.

## Round-trip verification

The desktop test sent five requests through Codex to the installed r002 bridge. All five returned `roundtrip: passed`. The user could continue typing and using the mouse. The visible phone page stayed in place. This test covered the existing round-trip event. A separate counter test still needs an independent reading before and after the event to verify exactly one increment.

An offline transport test sent a fixed 384-byte payload from a separate local process through stdout. The receiver checked six consecutive chunks totaling 750 bytes, including the response metadata. It verified the decoded bytes against an independently generated reference, confirmed process exit and an empty Windows job, then created the destination exclusively. It checked the file identity and contents before removal and verified that the parent directory was empty.

All 22 negative cases were blocked. Both a pre-existing destination and one created between the initial check and the write retained their identity and contents. A late response could not authorize a write. The receiver generated the chunk offsets and completion flags locally. The guest transport still needs independent verification of those fields, process exit and timeout behavior.

## Test coverage

The `tests/` directory covers contracts and transport. [Experiments](../experiments) explore display, focus, hold signals and page layout. The [orientation module](../modules/orientation) separates service, page generators, events and tests. Older direct desktop scripts are outside automated live operations. The full suite uses selected offline entry points and builds page archives in a temporary copy. Original exports and device checks are separate.

New Touch Portal pages need a visible “Zurück zu Main” button pointing directly to `(main)` in both orientations.
