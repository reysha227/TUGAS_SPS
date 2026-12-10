# Final Checklist — Tugas SPS E-Nose

Status yang digunakan: **LULUS**, **BELUM LULUS**, **TERKENDALA**. Pemeriksaan ini membedakan keberhasilan yang dapat diverifikasi dari target yang tidak dapat diuji karena sumber data tidak menyediakan label atau toolchain native tidak tersedia.

## Bukti P1–P8

| Proyek / persyaratan Bab 7 | Status | Bukti |
|---|---|---|
| P1 — Filter, transisi terhadap label/TVC, validasi leave-one-cut-out | LULUS | `outputs/P1_beef/metrics.json`, `leave_one_cut_out.csv`, `tvc_loo_predictions.csv`, `transition_detection.csv`, `filter_and_spectrum.png` |
| P2 — Fitur waktu/Fourier/integral, pembanding filter, dither sintetis | LULUS | `outputs/P2_pork/metrics.json`, `dft_window_padding.csv`, `dft_window_padding.png`, `confusion_matrix.png` |
| P3 — Prefix 30 s dan kurva waktu, kompensasi dinamik orde satu | LULUS | `outputs/P3_explosives/metrics.json` (`dynamic_compensation`, prefix 30/60/120/300 s), `filter_and_spectrum.png`; τ tetap 6 s mengikuti contoh modul |
| P4 — Segmentasi, SG turunan, korelasi silang/templat dan analisis spektral | LULUS | `outputs/P4_polymer/metrics.json`, `cycle_features.csv`, `onset_detections.csv`, `template_correlation.csv`, `onset_method_comparison.csv`, `stft.png` |
| P4 — Klasifikasi uap/regresi konsentrasi | TERKENDALA | Workbook hanya berisi satu rekaman tanpa target uap atau konsentrasi; `outputs/P4_polymer/metrics.json` mencatat analisis supervised tidak dijalankan |
| P5 — Fitur mentah, turunan, DFT pada sumbu tegangan | LULUS | `outputs/P5_ob/metrics.json`, `pca.png`, `filter_and_spectrum.png`, `confusion_matrix.png`; sumbu dinyatakan dalam V |
| P6 — Audit spike/saturasi, filter alternatif, dan evaluasi koreksi lintas-folder | LULUS | `outputs/P6_calibration/metrics.json`, `recording_quality.csv`, `filter_comparison.csv`, `batch_confusion_matrix.png` |
| P6 — Interpretasi folder sebagai batch eksperimental terverifikasi | TERKENDALA | Folder dipakai sebagai metadata domain-shift, bukan diklaim sebagai batch berprotokol terkonfirmasi; batasan ada di `reports/final/P6_Audit_kualitas_dan_pergeseran_antar_folder.pdf` |
| P7 — Regresi dua keluaran, LOMO, ketidakpastian, noise/drift sintetis | LULUS | `outputs/P7_nh3h2/metrics.json`, `loo_predictions.csv`, `regression_predictions.png`, `regression_filter_comparison.png` |
| P8 — Pencocokan objek/tanggal, fitur gas/NIR, evaluasi leave-one-object-out | LULUS | `outputs/P8_fruit/metrics.json`, `object_sensor_coverage.csv`, `labelled_object_day_manifest.csv`, `timestamp_gap_distribution.png`, `confusion_matrix.png` |
| P8 — Interpolasi/resampling di dalam sesi sebagaimana contoh paket | BELUM LULUS | Tidak dilakukan karena distribusi jeda memiliki gap panjang/tidak seragam; tidak menginterpolasi melintasi gap yang tidak dapat dibenarkan. Kebijakan dan batasan tercatat di `outputs/P8_fruit/metrics.json` dan laporan P8. |

## Rubrik umum Bab 7

| Persyaratan | Status | Bukti |
|---|---|---|
| Analisis awal dan statistik/plot dataset | LULUS | `outputs/audit/dataset_summary.csv`, `outputs/audit/loader_summary.json`, direktori `outputs/P1_beef`–`outputs/P8_fruit` |
| Minimal dua alternatif filter atau alasan sinyal tidak difilter | LULUS | Tabel/figur per proyek di `outputs/P1_beef`–`outputs/P8_fruit`; P8 mempertahankan data tak seragam tanpa resampling/FFT |
| DFT/PSD/STFT dan satuan frekuensi sesuai sumbu yang tersedia | LULUS | `outputs/P2_pork/dft_window_padding.png`, `outputs/P4_polymer/stft.png`, output spektral proyek; P5 memakai sumbu V dan P8 tidak mengklaim FFT |
| Split sesuai unit eksperimen, tanpa scaler lintas fold, metrik ketidakpastian | LULUS | Detail split dan metrik pada masing-masing `outputs/P*/metrics.json`; pengecualian/batas identitas sumber dijelaskan dalam laporan terkait |
| Laporan teknis 6–10 halaman, berbahasa Indonesia, dengan teori, metode, rumus, hasil, grafik, batasan, kesimpulan, pustaka | LULUS | Delapan PDF di `reports/final/`; tiap PDF dibuka dan diverifikasi 7 halaman |
| DOCX pasangan tersedia untuk tiap laporan | LULUS | Delapan berkas DOCX di `reports/final/`; semua dapat dibaca oleh python-docx dan memuat grafik/tabel |
| Angka laporan didukung artefak eksperimen aktual | LULUS | Laporan P1–P8 mengacu pada `outputs/P*/metrics.json`, tabel CSV, dan gambar yang sudah dihasilkan |
| Satu perintah menjalankan ulang pipeline P1–P8 | LULUS | `scripts/run_all.py`; petunjuk di `README.md` dan `reports/REPRODUCTION.md` |
| Pytest Python | LULUS | `48 passed`; perintah `.\.venv\Scripts\python.exe -m pytest python\tests -q` |
| Uji kesetaraan Python–Rust yang diminta checklist modul | TERKENDALA | Belum dapat dijalankan karena ekstensi PyO3 tidak dapat ditautkan tanpa `link.exe`; lihat `PROGRESS.md` |
| Demonstrasi GUI Python/QML dan screenshot aktual | LULUS | `python/gui/app.py`, `qml/Main.qml`, `qml/Plot.qml`, `outputs/gui/e_nose_signal_lab.png` |
| Rust unit tests dan uji kesetaraan PyO3 | TERKENDALA | `cargo check` lulus, tetapi `cargo test`/build PyO3 memerlukan `link.exe` yang tidak tersedia; hasil nyata dicatat di `PROGRESS.md` |
| Backend GUI Rust/cxx-qt | TERKENDALA | Qt developer tools, qmake, dan kompiler MSVC tidak tersedia; belum diklaim terimplementasi/lulus, dicatat di `PROGRESS.md` |

## Paket final

| Artefak | Status | Lokasi |
|---|---|---|
| Delapan laporan PDF dan DOCX | LULUS | `FINAL_SUBMISSION/reports/final/` |
| Kode analisis, GUI, skrip, dan konfigurasi | LULUS | `FINAL_SUBMISSION/python/`, `FINAL_SUBMISSION/qml/`, `FINAL_SUBMISSION/scripts/`, `FINAL_SUBMISSION/rust/` |
| Metrik, tabel, dan grafik P1–P8 | LULUS | `FINAL_SUBMISSION/outputs/P1_beef/` sampai `FINAL_SUBMISSION/outputs/P8_fruit/` |
| Ringkasan status analisis | LULUS | `FINAL_SUBMISSION/outputs/run_all_summary.json` |
| README, progress, panduan run, checklist | LULUS | Root `FINAL_SUBMISSION/` dan `FINAL_SUBMISSION/reports/` |

Data sumber mentah tidak disalin atau diubah. Untuk klaim/komponen berstatus TERKENDALA atau BELUM LULUS, status tersebut harus tetap dicantumkan saat presentasi.
