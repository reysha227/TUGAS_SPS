# Progress

Project stages follow `README.md`. Statuses reflect only work that has actually been run.

| Stage | Status | Evidence / command | Next action |
|---|---|---|---|
| Preparation: Python 3.12, dependencies, project skeleton | PASS | Python 3.12.10 venv; dependencies installed | None |
| A: dataset inventory, documentation, and loaders | PASS | 897 files inspected; 8/8 datasets; fruit schema and calibration discrepancy documented; loader tests passed | None |
| B: shared DSP and tests | PASS | DSP reference tests and four validation figures generated | None |
| C: P1-P8 analyses | PASS | Original full run: 8/8 passed in 202.146 s; P3 targeted dynamic-compensation refresh passed in 16.815 s; no full rerun | None |
| D: Rust, PyO3, and GUI | PARTIAL / BLOCKED | Python/PySide6/QML GUI and actual screenshot verified; Rust `cargo check` passes; native tests/builds blocked by missing MSVC linker and Qt tooling; cxx-qt GUI/parity not completed | Install approved local MSVC/Qt developer tooling, then build/test PyO3 and cxx-qt |
| E: reports and final verification | PASS (submission package assembled) | Eight Indonesian PDF/DOCX reports, each PDF verified at 7 pages; pytest 48 passed; `FINAL_SUBMISSION\` assembled | Native Stage D blockers remain disclosed |

## Initial environment and scope

- Workspace interpreter: Python 3.12.10 at `C:/Users/reysh/AppData/Local/Python/pythoncore-3.12-64/python.exe`.
- Initial interpreter had only `pip` installed; project dependencies are isolated in `.venv`.
- Initial dataset inventory: 8 expected dataset folders; 461 CSV, 421 TXT, 4 XLSX, 1 HDF5 and 7 dataset documentation PDFs. Counts exclude ZIP files, `__MACOSX`, `._*`, `.idea`, and `.git`.
- PDF text utility `pdftotext` was not found. Use local PyMuPDF extraction instead.
- Official `enose_sps` code is not present at the workspace root. Any implementation here is a reconstruction, not the lecturer's original code.
- Data files are treated as read-only. Bundled `.py` files are inventory-only and are not executed.

## Stage A execution record

- Environment: Python 3.12.10; NumPy 2.5.5; SciPy 1.18.1; pandas 3.1.2; openpyxl 3.1.5; h5py 3.16.0; scikit-learn 1.9.1; matplotlib 3.11.2; PySide6 6.12.1; pytest 9.2.0; maturin 1.16.0; PyMuPDF 1.28.2.
- Setup command: `C:/Users/reysh/AppData/Local/Python/pythoncore-3.12-64/python.exe -m venv .venv`; `& .\.venv\Scripts\python.exe -m pip install --timeout 180 --retries 5 -r requirements.txt` (initial network timeout retried successfully).
- Audit: `& .\.venv\Scripts\python.exe scripts\audit_datasets.py` completed successfully; 897 dataset/module files inspected; 8 expected datasets found; zero file parsing errors; latest measured runtime 68.78 s.
- Loader counts and median samples (actual execution): beef 12/2220; pork 420/60; explosives 420/300; polymer 1/3800; OB 99/15; calibration 419/1454; NH3/H2 35/1501; fruit 276/63 after handling the verified schema variants.
- Calibration reconciliation: 419 `.txt` paths (210 and 209 in its two subfolders) versus the 418 module reference; one filename has `50-ppm` rather than `50ppm`, and 69 paths contain byte-identical content to another path. Files are retained and the reference is not imposed.
- Calibration validity: 378/419 recordings contain values below -1000 (107,421 values total); 8/419 contain exact -5000 (92,781 values), versus six files in the module narrative. Four have single-sample hits; four have contiguous runs of 314, 320, 537, and 1204 samples. 301/419 timestamp axes are irregular.
- Fruit reconciliation: raw CSVs have 276 object IDs. Thirty series had been skipped because Mango NIR names its label column `level` and Strawberry NIR/Carrot MQ4 have no label column; the loader now preserves these with `label=None` where needed.
- Labels observed: pork seven codes × 60; explosives `No_explosives` 177 and `Explosives` 243; OB 11 classes × 9. Pork code meaning remains unverified beyond retaining source code.
- `& .\.venv\Scripts\python.exe -m pytest python\tests -q`: 11 passed (last run 5.43 s).
- `& .\.venv\Scripts\python.exe scripts\prepare_datasets.py`: 8/8 examples and plots generated (last run 6.76 s) under `sample_data/` and `outputs/audit/initial_figures/`.
- Detailed evidence: `outputs/audit/dataset_summary.csv`, `loader_summary.json`, `file_inventory.json`, and `audit_notes.md`; extracted local PDF text is in `outputs/audit/documentation_text/`.
- Next: continue with P1–P8 only after remaining calibration chemical/batch labels are validated. No P1–P8 experiments are claimed complete.

## Stage B execution record

- Implementation: `python/enose_sps/dsp.py`. Direct algorithms include shift-and-add convolution; moving average/Gaussian; Vandermonde least-squares Savitzky–Golay and derivatives; central difference/correlation; direct DFT, radix-2 FFT/IFFT and Goertzel; windows, periodogram/Welch/STFT; windowed-sinc FIR; prewarped bilinear Butterworth; DF-II-T `lfilter`, steady-state initial conditions and odd-padded `filtfilt`; median/Hampel; baseline correction; response features; first-order sensor response/dynamic compensation; magnitude response and group delay.
- Validation command: `& .\.venv\Scripts\python.exe -m pytest python\tests -q` completed with 45 passed in 10.18 s. Numerical references use NumPy/SciPy with `rtol=1e-5`, `atol=1e-8`; group delay below -150 dB is excluded as undefined/unstable.
- Additional checks: direct DFT/FFT errors were 2.9e-14/2.0e-15 in the smoke vector; Butterworth coefficients for orders 1, 2, 4, and 5 matched SciPy within 9e-16; SG interior matched within 4.5e-15.
- Plot command: `& .\.venv\Scripts\python.exe scripts\make_dsp_validation_figures.py` generated `outputs/dsp/01_convolution_smoothing.png`, `02_spectral_window_psd.png`, `03_filter_response_phase.png`, and `04_robust_baseline_features.png`.
- Stage A correction: fruit has 276 source object IDs; the previous loader omitted 30 because Mango NIR uses `level` and Strawberry NIR/Carrot MQ4 omit a label column. Those rows are now kept and unlabeled records use `label=None`.
- Calibration remains 419 paths versus 418 in the module; 69 files are extra paths with byte-identical content to another file. Eight recordings contain `-5000`, versus six stated in the module: four have a single isolated hit and four have consecutive runs of 314, 320, 537, and 1204 samples. No raw data was changed or removed.
- Diagnostics: Pylance reported no errors in `python/` or `scripts/` at final check.

## Stage C full-data execution

- Added `python/enose_sps/projects.py` and `scripts/run_all.py`; `--project P1`..`P8`, `--smoke`, per-project outputs and JSON status summary are wired. Data is read from existing loaders; no source dataset was changed.
- Final command: `.\.venv\Scripts\python.exe scripts\run_all.py`; all eight full-data analyses passed in 202.146 s. `outputs\run_all_summary.json` records per-project status/runtime; each `outputs\P*_*\` directory holds metrics, analysis, tables and figures.
- P4 has one 3800 × 56 workbook without analyte targets; 47 complete 80-sample cycles and 40 trailing samples were retained separately. SG-derivative and first-cycle normalized-template counts are compared, but neither can be scored against ground truth.
- P8 timestamp parsing now retains actual UTC epoch seconds (the pandas integer backing-unit had previously been incorrectly assumed to be nanoseconds). UTC-date intersection matches all four streams for 856 object-day sessions across 69 objects; 836 labeled sessions from all 69 objects were evaluated, with 20 ambiguous sessions excluded. Observed source classes are Ripe, Rotten, Intermediate fresh, Unripe, and Fresh. Fusion object-held-out accuracy 0.754, balanced accuracy 0.661, macro-F1 0.657; the five-class result remains exploratory and class-imbalanced.
- P8 stores per-sensor feed IDs, daily coverage, gap distribution, date-session manifest and leave-one-object-out folds. No interpolation or FFT is applied to irregular streams. Labels are source-derived daily modes and conflicting/tied labels are excluded.
- Existing dataset limitations remain: P4 has no supervised targets; P3 augmented-source lineage is unavailable; P5 independent batch IDs are unverified; P6 filename labels and batch-folder meaning have limits documented in its report.
- `.\.venv\Scripts\python.exe -m pytest python\tests -q` passed 48 tests after the final code run. No raw dataset files were edited.

## Stage D implementation and environment check

- Added Rust DSP library/CLI (`rust\enose-dsp`) and optional PyO3 source. `cargo check --manifest-path rust\enose-dsp\Cargo.toml` passed.
- `cargo test` and the PyO3 build cannot link: actual error `linker 'link.exe' not found`. Cross-language equivalence and Rust unit tests are therefore not verified.
- The Python PySide6/QML GUI (`qml\Main.qml`, `qml\Plot.qml`) supports local sample selection, channel, filter/parameters, signal/spectrum/filter response, features and filtered CSV export. Backend tests passed; the Rust engine is optional and unavailable until its extension builds.
- Offscreen Qt smoke and an actual rendered screenshot passed; screenshot: `outputs\gui\e_nose_signal_lab.png`. No system configuration was changed.
- `link.exe`, `cl.exe`, `qmake.exe`, CMake and `cxx-qt` are unavailable. A cxx-qt application/backend was not completed; native Windows GUI and Rust parity remain blocked, not claimed as passed.

## Stage E reports and reproducibility

- `scripts\make_reports.py` generated the concise project notes; `scripts\finalize_reports.py` created eight Indonesian final DOCX reports using saved measurements and figures. Microsoft Word exported the PDF pairs into `reports\final`.
- All eight final PDFs were opened and checked for readable text and exactly 7 pages; each DOCX reopened successfully and contains tables/figures. This meets the 6–10 page target without rerunning the complete analyses.
- P3 alone was rerun to implement the module's first-order dynamic compensation example with fixed τ=6 s; its targeted run passed (16.815 s). The original 8/8 full-batch result (202.146 s) remains historical evidence. `outputs\run_all_summary.json` was rebuilt from the eight saved full-data metrics and labels the historical batch duration separately from the targeted P3 refresh; the P3-only execution record is retained at `outputs\P3_explosives\p3_refresh_run_summary.json`.
- Final post-change Python validation: `.\.venv\Scripts\python.exe -m pytest python\tests -q` — 48 passed in 38.07 s. PDF/DOCX validation also passed for all eight reports.
- `FINAL_SUBMISSION\` contains the Python/Rust/QML code, scripts, saved outputs, reports, GUI screenshot, run documentation and checklist. Original datasets are intentionally excluded; no raw dataset files were edited.
- `FINAL_CHECKLIST.md` records Bab 7, rubric, report, GUI, and native-toolchain statuses with evidence locations. P4 supervised classification/regression remains unavailable without target labels; P8 irregular-stream interpolation is not performed across long gaps. These are documented constraints rather than invented results.
- Native Rust tests/PyO3 parity and cxx-qt remain blocked by missing `link.exe` and Qt developer tools. `cargo check` did pass. No system software was installed and raw datasets were not modified.