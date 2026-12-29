# S01 · Page package dependencies

[Deutsch](README.de.md)

A TPZ2 with two pages and nine values plus a separate TPE form a synthetic example of the r008 native instance navigation package. [soll.json](soll.json) defines the expected mappings independently of the generated files. Both pages have a visible “Zurück zu Main” button pointing directly to `\(main).tml`. In an automated setup, select Stop before leaving.

## Run

Use Python 3.12 from the repository root.

```powershell
python -B experiments/page-lab/abhaengigkeiten/test_abhaengigkeiten.py
python -B experiments/page-lab/abhaengigkeiten/beispiele.py
python -B experiments/page-lab/abhaengigkeiten/pruefen.py .build/page-lab/abhaengigkeiten/seiten.tpz2 --tpe .build/page-lab/abhaengigkeiten/passend.tpe --soll experiments/page-lab/abhaengigkeiten/soll.json
```

The generator requires a new output directory at `.build/page-lab/abhaengigkeiten`. Tests create fresh files in temporary directories and clean them up after checking. For negative cases, omit the TPE path, use `fremd.tpe`, or omit `--soll`.

| Files and expectations | Expected status |
|---|---|
| Matching TPE and expectations | `passend` |
| No TPE, expectations supplied | `fehlend` with event name |
| Unrelated TPE and expectations | `fremd` with missing and unrelated event mappings |
| No expectations | `unbekannt`, even with a TPE |

`abweichend` reports further differences when the event identity matches. These include the mode value, AUTO branch, dynamic instance, both orientation targets and return paths. Results include page targets, value IDs, event names and differences. CLI exit codes are 0 for a match, 1 for any other status and 2 for file or read errors.

## Scope

The checker targets synthetic S01 files. It expects two TPZ2 JSON files without image attachments, root-level pages and a native rotation event with seven actions. The saved grid must have 15 rows of 15 objects, including empty objects. Visible row and column counts must be integers from 1 to 15. Grid errors return 2 and identify the page. A page package alone cannot establish all external global event dependencies.

These lab fixtures support structural comparisons. The full Touch Portal format, imports, action execution and device behavior require separate checks.

## MCP adapter (S02)

`mcp.cjs` exports the read-only `validate_page_package` descriptor and `call(args, signal)`. It runs only these scenarios with the Python generator and file checker.

| `scenario` | Result |
|---|---|
| `matching` | `valid: true`, report `passend` |
| `missing` | `valid: true`, report `fehlend` |
| `foreign` | `valid: true`, report `fremd` |
| `unknown` | `valid: true`, report `unbekannt` |
| `invalid-raster` | `valid: false`, `invalid-package` |

The host variable `FX_TP_PYTHON` selects the interpreter, defaulting to `python`. The only accepted field is `scenario`. The fixed Python entry point runs in a temporary directory under `.build/page-lab`. Each adapter launches one child process directly and stops it on cancellation, after ten seconds or above 16 KiB total output. The temporary directory is removed after exit.

Errors outside package assessment include `invalid-input`, `cancelled`, `busy`, `timeout`, `limit` and `package-check-failed` for process, file or response errors. Only reports validated against the fixed synthetic contents reach the MCP caller.

Run isolated tests from the root with the host's intended Python interpreter.

```powershell
$s02Python = if ($env:FX_TP_PYTHON) { $env:FX_TP_PYTHON } else { 'python' }
& $s02Python -B experiments/page-lab/abhaengigkeiten/test_abhaengigkeiten.py
& $s02Python -B experiments/page-lab/abhaengigkeiten/test_mcp_szenario.py
node --test experiments/page-lab/abhaengigkeiten/mcp.test.cjs
```

These tests call the adapter directly. Shared MCP integration and stdio transport are tested separately. The [editor comparison](editorvergleich/README.md) prepares a separate import and export trial with the same fixtures.
