# Paket Pengumpulan — Tugas SPS

Paket ini memuat kode, artefak eksperimen P1–P8, GUI Python, dan laporan teknis final PDF/DOCX. Baca `FINAL_CHECKLIST.md` dan `PROGRESS.md` untuk status tiap persyaratan serta bukti dan kendala yang tersisa.

## Menjalankan

Jalankan dari folder ini pada Windows, setelah menyiapkan Python 3.10+ dan membuat virtual environment:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\run_all.py
.\.venv\Scripts\python.exe -m pytest python\tests -q
run_gui.bat
```

Analisis penuh membaca dataset asli dari `Datasets\` dengan struktur folder proyek. Dataset mentah sengaja tidak disalin ke paket agar salinan sumber tetap utuh dan tidak diduplikasi; salin dataset asli ke struktur tersebut sebelum menjalankan ulang pipeline. Artefak hasil yang sudah tersimpan ada di `outputs\`.

## Isi

- `reports\final\`: delapan laporan final DOCX dan PDF; PDF masing-masing 7 halaman.
- `outputs\P1_beef` sampai `outputs\P8_fruit`: metrik, tabel, grafik, dan catatan eksperimen.
- `python\`, `qml\`, `rust\`, `scripts\`: implementasi, GUI dan skrip.
- `FINAL_CHECKLIST.md`: status persyaratan dan lokasi bukti.
- `PROJECT_README.md`, `PROGRESS.md`: spesifikasi dan catatan pekerjaan.

GUI yang dapat dijalankan adalah backend Python/PySide6/QML. Build/test Rust-PyO3 serta backend cxx-qt belum lulus karena linker MSVC dan Qt developer tools tidak tersedia; lihat checklist sebelum mengklaim fitur tersebut.
