# Reproduction and GUI Guide

## Python analyses
From the workspace root, activate the existing virtual environment or use its executable:

```powershell
.\.venv\Scripts\python.exe scripts\run_all.py
.\.venv\Scripts\python.exe -m pytest python\tests -q
```

Use `--project P1` through `--project P8` for a single analysis and `--smoke` for a smaller development run. A project failure is recorded in `outputs/run_all_summary.json` and causes a nonzero exit status.

## Final reports
The final Indonesian reports are supplied as seven-page DOCX and PDF files under `reports\final`. To regenerate the DOCX files from the saved metrics and figures, run:

```powershell
.\.venv\Scripts\python.exe scripts\finalize_reports.py
```

To export the resulting DOCX files to PDF using the locally installed Microsoft Word:

```powershell
.\scripts\export_reports_pdf.ps1
```

The final report export was verified locally; regenerating PDFs requires Microsoft Word on Windows.

## GUI
Run `run_gui.bat` or `.\.venv\Scripts\python.exe python\gui\app.py`. The GUI opens local unified samples and exports filtered CSVs; no network access is required.

## Rust and Windows-native build status
`cargo check --manifest-path rust\enose-dsp\Cargo.toml` validates Rust source without linking. The PyO3 build and Rust unit tests require the MSVC linker; this environment reports `link.exe not found`. The cxx-qt application additionally requires Qt 6 developer tools, qmake and a C++ compiler. These build paths are not reported as passing.

## Interpretation and boundaries
Never interpret the P4 onset counts as labeled ground truth, the P8 object-held-out score as a stable population classifier, or augmented explosives records as independent if source lineage is unavailable. Raw datasets remain unchanged.
