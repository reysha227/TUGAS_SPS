# Dataset audit (automated inventory)

Raw dataset files were opened read-only. Bundled Python code was listed but never executed.
Reference counts are copied from README and are explicitly not treated as verified measurements.
Delimited numeric parsing is structural only; it does not infer axis units, labels, sensor order, or sampling frequency.
Loader counts and signal statistics are computed by iterating the implemented local loaders; reference differences are not auto-corrected.

| ID | Files | CSV | TXT | XLSX | HDF5 | Parse errors | Tabular rows / HDF5 shapes | Reference count (unverified) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| beef | 2 | 0 | 0 | 1 | 0 | 0 | 26652 | 12 |
| pork | 421 | 420 | 0 | 0 | 0 | 0 | 32400 | 420 |
| explosives | 3 | 0 | 1 | 0 | 1 | 0 | 420 | 420 |
| polymer | 2 | 0 | 0 | 1 | 0 | 0 | 3802 | 1 |
| ob | 3 | 0 | 0 | 2 | 0 | 0 | 198 | 99 |
| calibration | 422 | 0 | 420 | 0 | 0 | 0 | 609374 | 418 |
| nh3h2 | 2 | 1 | 0 | 0 | 0 | 0 | 52535 | 35 |
| fruit | 41 | 40 | 0 | 0 | 0 | 0 | 18174 | 276 |

## Loader reconciliation

| ID | Observed recordings | Reference (unverified) | Difference | Median N | NaN | Inf | Records with values < -1000 | Values < -1000 | Records with -5000 | Values == -5000 | Irregular time axes | Axis units |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| beef | 12 | 12 | 0 | 2220 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | {'min': 12} |
| pork | 420 | 420 | 0 | 60 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | {'s': 420} |
| explosives | 420 | 420 | 0 | 300 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | {'s': 420} |
| polymer | 1 | 1 | 0 | 3800 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | {'s': 1} |
| ob | 99 | 99 | 0 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | {'V': 99} |
| calibration | 419 | 418 | 1 | 1454 | 0 | 0 | 378 | 107421 | 8 | 92781 | 301 | {'s': 419} |
| nh3h2 | 35 | 35 | 0 | 1501 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | {'sample': 35} |
| fruit | 276 | 276 | 0 | 59 | 0 | 0 | 0 | 0 | 0 | 0 | 266 | {'s': 276} |

## Reconciled Stage A differences

- Calibration has 419 source paths (210 in `jiaozhdf`, 209 in `jiaozhun`) versus the module's 418. One filename uses `50-ppm` instead of `50ppm`; the raw files also contain byte-identical content under distinct filenames. Counts were not forced to the reference.
- Exact `-5000` occurs in 8/419 calibration recordings, while the module narrative says 6. Four files have only one such sample; four have consecutive runs (314, 320, 537, and 1204 samples). These categories distinguish isolated dropout from long saturation without dropping data.
- Fruit has 276 object IDs across the 40 CSV files. The previous loader omitted 30 series from three schema variants: Mango NIR uses `level`, Strawberry NIR and Carrot MQ4 omit a label column. The loader now preserves them, using `None` when no label exists.
- Fruit session segmentation/resampling is not implemented here; irregular timestamps remain on their original seconds axis and are not assigned an `fs_hz`.

Inspected files: 897
Elapsed seconds: 68.78

Detailed per-file parsing results: `file_inventory.json`.
Loader-level counts/statistics: `loader_summary.json`.
