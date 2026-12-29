# S03 · Import and export in the Windows editor

[Deutsch](README.de.md)

Compare the synthetic S01 package check with an isolated Touch Portal test profile. The comparison covers two pages, nine values, a separate global event mapping and both direct return paths to Main.

## Prepare files

Run Python 3.12 from the repository root.

```powershell
python -B experiments/page-lab/abhaengigkeiten/editorvergleich/vorbereiten.py
python -B experiments/page-lab/abhaengigkeiten/editorvergleich/vorbereiten.py --gastpaket
python -B experiments/page-lab/abhaengigkeiten/editorvergleich/test_vergleich.py
```

Sources appear under `.build/page-lab/s03/quelle/`. The `manifest.json` records SHA-256 and size for the TPZ2, both TPE files and expectations, plus four S01 results. The ZIP at `.build/page-lab/s03/s03-gast.zip` contains those sources, a standalone Python comparison, its S01 checker and a checksum list. Existing outputs are preserved.

## Prepare the guest

1. Use an isolated test guest. Confirm the target, active local desktop, exclusive write access, Touch Portal version, guest profile and separate installation. Keep physical devices disconnected. Inventory existing pages, values, global events and `(main)`.
2. Check that the S01 names and value IDs are available. Resolve collisions before continuing. Preserve existing contents. Create and confirm a checkpoint for the assigned guest before changes. Record the initial editor state for recovery.
3. Transfer the ZIP to a new guest work directory such as `C:\Temp\S03\`. Restore the guest service interface to its prior state. Check SHA-256 for the ZIP and contents against the host reference.

Example extraction and verification in guest PowerShell.

```powershell
Set-Location C:\Temp\S03
Get-FileHash -LiteralPath .\s03-gast.zip -Algorithm SHA256
Expand-Archive -LiteralPath .\s03-gast.zip -DestinationPath .\arbeit
Set-Location .\arbeit
$manifest = Get-Content -LiteralPath .\gast-manifest.json -Raw | ConvertFrom-Json
foreach ($file in $manifest.dateien.PSObject.Properties) {
    $item = Get-Item -LiteralPath $file.Name
    $hash = (Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash
    if ($item.Length -ne $file.Value.bytes -or $hash -ne $file.Value.sha256) {
        throw "Gastdatei weicht ab: $($file.Name)"
    }
}
New-Item -ItemType Directory -Path .\ausgabe | Out-Null
```

## Touch Portal editor procedure

Use only the assigned test profile. Begin with the r008 import paths. Record the actual UI when labels differ. Keep both pages on Stop or the stored non-AUTO value `Start`. Inspect rotation only as a saved editor mapping.

| Step | Action and visible evidence |
|---|---|
| 1 · Baseline | Record version, profile, Main, pages, values and unfiltered events. Both pages, nine IDs and two S01 event names must be absent. |
| 2 · Page import | Pages → gear → Import Page, selecting only `quelle/seiten.tpz2`. Record preview and actual contents separately. Identify both pages and all nine values by name or ID. |
| 3 · Main buttons | Check each grid and “Zurück zu Main” label. Verify the saved `Go To Page` action points directly to `(main)` in the button editor. No device press needed. |
| 4 · Missing TPE | Check the event list immediately after page import. Report absence only if the full list or an unambiguous search excludes the expected name. |
| 5 · Page export | Export both S01 pages with available values as TPZ2. If individual exports are required, use one per page. Record filenames under `ausgabe/` and verify the selection in the dialog. |
| 6 · Unrelated TPE | Events → plus → Import Event, using `quelle/fremd.tpe`. Record the response. If created, check only the name, mode value and both targets, then export separately. The editor may flag missing targets or values. Disable and remove only this test event if present. |
| 7 · Matching TPE | Import `quelle/passend.tpe` the same way. Check name, `When Device Rotates`, mode, AUTO conditions, 1 → portrait, 2 → landscape and `Instance Name` from the same rotation. Compare the seven actions where visible. Avoid triggering the event. Export separately while unchanged. |
| 8 · Compare | Compare actual page exports and each available TPE. Recheck pages and values after event import. Export affected pages again if changed or unclear. Record unavailable exports as open. |
| 9 · Without expectations | Repeat without `--soll`. The checker must report unknown global event completeness. An editor display without reliable mapping cannot establish completeness either. |

The unrelated TPE deliberately points to different targets and a different mode. Record acceptance, modification or rejection separately. Avoid creating missing pages or values to force import.

## File comparison in the guest

Example combined export at `ausgabe/seiten.tpz2`.

```powershell
python -I -B -X utf8 .\pruefer\editorvergleich\vergleich.py .\quelle\seiten.tpz2 .\ausgabe\seiten.tpz2 --tpe .\ausgabe\passend-editor.tpe --soll .\quelle\soll.json
```

For two exports, pass the second TPZ2 as another positional argument. Omit `--tpe` for a missing event. For the unrelated mapping use the actual `fremd-editor.tpe` export if available. Omit `--soll` for the case without expectations.

The checker reads the S01 TPZ2 structure (ZIP version 2 with `data.json`, root folder and stored 15×15 matrix). It merges equal value definitions across one or two exports and reports conflicts. It checks grid, direct Main action, value definitions, changed page fields and additional Main action fields. Event comparison reuses S01 mode, direction and instance checks.

Results include `struktur`, the `paket` report with S01 status, both `main` findings, active simple value references under `readout` and `editorbestand: ungeprüft`. Missing definitions are listed by page and button. Normalized and added fields count as structural changes. The direct Main check covers known required fields. Evaluate other effects separately in the editor. Exit 0 means matching structure and S01 report, 1 indicates another finding or unknown completeness, and 2 indicates a file or structure error. Investigate different ZIP layouts separately.

### Observed export

In an isolated Touch Portal 4.7 Build 2 profile, the editor showed both pages and all nine values after import. A combined export with values enabled contained only the mode definition. Eight simple readout references per page remained. Both direct Main actions matched. Page IDs and additional button fields changed. The checker reported eight missing value IDs. A synthetic negative test now checks retained references and missing definitions together.

The free edition displayed Pro prompts on import and in the page grid. Event import required Pro before file selection. TPE import and export remain open. A comparison in an unlocked editor is needed to assess the edition's effect. The cause of missing values remains unknown.

## Evidence and recovery

Record actual editor state, synthetic exports with SHA-256 and file reports separately. Device behavior remains open.

Disable and remove the test events. Check for additional references before removing both test pages and all nine test values. Compare with the baseline including `(main)`. If removal is unclear or the baseline differs, stop and use the agreed checkpoint only if no other guest work is affected. Synthetic exports may remain in the isolated guest work directory. Confirm restored desktop and available write access.

## Check value delivery offline

```powershell
python -X utf8 -B experiments/page-lab/abhaengigkeiten/editorvergleich/wertlieferung.py export.tpz2 --soll wert-ids.json
python -X utf8 -B experiments/page-lab/abhaengigkeiten/editorvergleich/test_wertlieferung.py
```

A second TPZ2 path adds to the same delivery. The optional expectations file is a JSON list of independently specified IDs such as `["_fx_s01_01", "_fx_s01_02"]`. Output lists readout and direct value action references, missing definitions for used values and missing definitions for explicitly expected unused values. Without expectations, completeness remains unchecked. An explicitly empty list is valid.

Exit 0 confirms complete explicit expectations and no detected missing used definitions. Exit 1 indicates a gap or unchecked expectations. Exit 2 indicates an input or archive error. Global events, other reference types and editor contents remain unchecked.
