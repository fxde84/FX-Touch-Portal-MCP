# Page state from API 10 messages

[Deutsch](README.de.md)

W01 · Isolated in-memory reader for synthetic messages. Node.js 24.22.1, project version 0.5.0, baseline `8a77063`.

## Sources and limits

- During pairing, `info` can report a relative page path with extension for the primary device and a list of secondary devices with `tpDeviceId`. Paths can be empty at startup. The vendor attributes these fields to API 9. [Pairing](https://www.touch-portal.com/api/index.php?section=communication_setup_connection)
- A `broadcast` with `event: pageChange` may report the target name, the previous name since API 8 and the device ID since API 9. It contains no full page path. [Broadcast](https://www.touch-portal.com/api/index.php?section=communication_listen_broadcast)
- The [r002 reference](../../../references/r002/referenz/r002-entry.json) and [r002 core](../../../references/r002/fxtest/core.cjs) provide the API 10 baseline. The core marks itself ready on `info` and handles the configured action responses. Neither it nor the [current core](../../../apps/touch-portal-plugin/fxtest/core.cjs) forwards page fields or evaluates `pageChange`.
- The [HG01/HG02 probe](../../display/probe.py) compares a secondary device's ID from `info` with broadcast `deviceId`. The primary device requires separate confirmation. A fresh pairing response supplies the subsequent path comparison.

## Model and validity

`createModel()` in [modell.cjs](modell.cjs) creates the reader. `start()` opens a new connection and returns its `receive(message)` and `disconnect()` methods. Inputs are decoded synthetic JSON objects. `read()` returns an independent snapshot. Real transport and pairing require separate tests.

| Field | Meaning |
|---|---|
| `connection` | `awaiting-info` waits for pairing, `paired` has received it and `disconnected` indicates disconnection. |
| `infoPath` | Path and source from `info`. `last-info-report` means no change has been observed. `superseded` marks a path after an assigned change. `uncertain` follows a potentially relevant unassigned change. `unknown` includes a reason for missing, invalid or unrecognized values. |
| `info.secondary` | `reported-list`, `reported-empty`, `missing` or `invalid-or-over-limit`. An empty array records an empty report at that time. Actual device count requires separate evidence. |
| `latestChange` | Last change received in this connection, with optional target and previous names and assignment status. `received-in-connection` confirms receipt only. |
| `lastAssignedChange` | Last unambiguous change for a secondary role. An unassigned change makes it `uncertain`. |
| `association` | The documented pairing response lacks a primary ID. Secondary assignment requires exactly one matching `tpDeviceId` and IDs for every entry. Missing, unmatched or duplicate IDs give a reason and `role: null`. |
| `editor`, `display` | Both `unknown`. Each needs independent observation. |

Roles `secondary-N` follow the current list order. Unknown IDs never imply the primary device. Page name, device name, IP and matching path cannot establish a device mapping. Different folders can contain identically named pages.

The model accepts four fixed paths and three page names. Other values become `unknown`. Eight secondary entries and 128 characters per ID are model limits only. IDs are compared in memory. Output includes roles and assignment results without raw IDs or additional fields.

An unassigned change makes all potentially affected reports uncertain. An assigned change preserves the former path as historical evidence. The new page name cannot establish a replacement path. An empty target stays unknown even with a valid mapping.

`disconnect()`, `closePlugin`, refused pairing and unexpected repeated `info` clear all values and mappings. A new connection starts empty. The model conservatively expects one initial response. It discards late handlers from replaced connections. Read again for a current snapshot.

**Validity limit:** `last-info-report` and `latest-assigned-report` represent received messages. An active pairing provides no independent device check, guarantee of message completeness, sender timestamp or sequence. Delays, lost messages and device effects remain open.

## Reproduce the simulation

Run from the root.

```powershell
node --test experiments/background/seitenstand/test.cjs
```

The test includes messages and expected results. No service is required.

| Cases | Verified on 20 December 2026 |
|---|---|
| 1–4 · Startup | Unknown before `info`, empty paths distinct from a missing list, known sources and same names in different folders preserved. |
| 5–7 · Assigned changes | Distinct secondary roles, superseded path, separate reported name and unknown missing name. |
| 8–12 · Ambiguous assignment | Missing, unknown or duplicate IDs and invalid, incomplete or oversized lists prevent assignment. Affected reports become uncertain. |
| 13–14 · Input limits | Unknown values become `unknown`, extra fields omitted, unrelated messages ignored. |
| 15–18 · Shutdown and reconnect | Disconnect and `closePlugin` clear state. Old handlers are ignored. Rejected or repeated `info` ends state. Returned snapshots cannot change the reader. |

All 18 tests passed in simulation. Source and file checks used the references and source tree. W01 did not test desktop or devices.

## MCP read adapter

[mcp.cjs](mcp.cjs) exports `get_page_state` and `call(args, signal)` for simulation. The sole argument is `scenario`. Each call creates an independent model.

| Scenario | Synthetic sequence |
|---|---|
| `before-info` | Connection and page change before pairing response |
| `startup` | Empty startup path and empty secondary list |
| `assigned-change` | Two secondary roles, change assigned to the first |
| `unassigned-change` | Change without device ID, uncertain path reports |
| `disconnected` | Assigned change followed by disconnection |
| `reconnected` | New pairing after disconnect, late old messages ignored |

Success returns `{valid: true, scenario, state}` with fixed synthetic paths, names and roles. A valid scenario may include disconnection or unknown assignment. Invalid input returns `{valid: false, error: 'invalid-input'}`. An already aborted signal returns `{valid: false, error: 'cancelled'}`.

The adapter runs synchronously in memory. The shared server adds source, mode and receipt time.

```powershell
node --test experiments/background/seitenstand/test.cjs experiments/background/seitenstand/mcp.test.cjs
```

Local checks cover all scenarios, the descriptor, invalid arguments, cancellation and independent calls. Shared MCP transport is tested separately.

## Planned Windows comparison

1. Record plugin revision, API, desktop version, starting pages, bindings and recovery steps in the test area. Check pairing and observation first. r002 needs a separate interface review before it could forward page fields.
2. Compare cold startup with reader startup during an active session. Check reported paths against an independent authorized Windows observation. Record editor, saved page and device display separately. Confirm the primary binding independently.
3. Observe one defined change per device. Compare source and destination names, ID match, fresh reading, visible change and the unchanged second device. Stop on unclear assignment or contradiction. Test plugin disconnection and a disconnected mobile device separately.
4. Sample focus passively using [fokus.py](../fokus.py) and `GetGUIThreadInfo` before, during and after reads. Use four seconds before and after, target 20 ms samples, and record deviations, failures and maximum gaps. Gaps above 100 ms are insufficient for this comparison. Check typing and mouse interaction separately. Only sampled times are covered.
5. Stop the reader and verify original pages and connections. New test pages require a visible “Zurück zu Main” button pointing directly to `(main)`. Record sanitized roles and fixed statuses only.

This Windows comparison is pending.

## Rollback

Regular entry points do not load the standalone model. Removing this isolated experiment reverses it. Tests leave no persistent state. Before server integration, the adapter alone can be removed with `mcp.cjs`, `mcp.test.cjs` and the matching documentation section while retaining the model.
