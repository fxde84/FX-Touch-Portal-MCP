# Screen orientation

[Deutsch](README.de.md)

| Folder | Purpose |
|---|---|
| [src](src) | MCP service for simulated and received messages, local mapping |
| [pages](pages) | Test page generators, embedded HTML and earlier experiments |
| [events](events/README.md) | Rotation event, instance and orientation mapping |
| [tests](tests) | MCP process, expiry, page models, archive validation and browser layout |

Page and bridge revisions are independent. The r008 pages use a native global event. The r009 button test explores which device triggered a press. The r005 bridge archive observes orientation.

## Offline tests

Run from the root with development dependencies installed.

```powershell
node modules/orientation/tests/test.cjs
node modules/orientation/tests/test_live.cjs
python -B modules/orientation/tests/test_instanz_r008.py
python -B modules/orientation/pages/tasten_r009.py
python -B modules/orientation/tests/test_tasten_r009.py
```

The second command starts read mode with a synthetic local session. It accesses no installed instance. Generated pages go to `.build/orientation/`. Existing outputs with different contents are preserved.

The optional `python -B modules/orientation/tests/test_export_r008.py` requires original local exports under `.local/exports/orientation/export-r008/`. It runs separately from automation. The ZIP contains a TPZ2, a TPE and import instructions. Import the native event separately from the pages.

## r009 editor comparison

The checker reads a TPZ2 and the r009 generator output in memory. It reports the checksum and differing field paths without modifying archives. Without a file argument it checks synthetic matches and differences. The lab runs this checker automatically once tracked.

```powershell
python -B modules/orientation/tests/test_export_r009.py
python -B modules/orientation/tests/test_export_r009.py .build/orientation/FX-Tastenprobe-r009.tpz2
python -B modules/orientation/tests/test_export_r009.py .local/exports/orientation/FX-Tastenprobe-r009-Editor.tpz2
```

The second line uses the generated package. The third needs a saved export from an isolated Touch Portal editor. Exit 0 means matching structure, 1 indicates differences and 2 indicates unreadable or unknown structure.

The comparison covers ZIP entries and CRC, version, page fields, tile positions, ordered actions and events including activation fields, six values by unique ID and flows. Key fields include

- the local press source when saving and pressing, plus both device ID comparisons
- native button state, both state branches, titles, colors and the “Taste” display
- separate A/B stores, displays and reset values
- text, position, size and direct destination of the Main button.

ZIP compression, entry ordering, JSON formatting, object key order and value order do not affect the comparison. Tile, action and event order remain significant. Changed types, missing or extra fields and altered IDs are reported. The four additional inactive visualization fields seen in r008 and other editor additions remain unverified for r009 and are treated as differences.

### Isolated editor test

1. Use a dedicated guest with a separate test profile and known Touch Portal build. Save a restore point and the empty baseline. Keep production devices and profiles separate.
2. Record the generated package and checksum. Import in the guest editor and capture the dialog, counts of pages and values and visible grid. Stop on conflicts.
3. Inspect the actions and bindings for “A merken”, “B merken”, “Taste 05”, “Leeren”, four display fields and “Zurück zu Main” in the editor only. Avoid mobile execution.
4. Export the imported page and six values as a separate TPZ2. Run the checker. For differences, inspect field paths and editor display before deciding on normalization or source changes.
5. Check dependencies before removing the test page and values or restore the saved profile and verify it. Keep checksums and the sanitized comparison locally.

A successful editor test confirms desktop import and export structure. Press source, state branches, separate stores, device displays, reopening and return to Main still require mobile testing.
