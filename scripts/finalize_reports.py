"""Build seven-page Indonesian DOCX reports from existing measured outputs."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
FINAL = ROOT / "reports" / "final"

PROJECTS: dict[str, dict[str, Any]] = {
    "P1": {
        "folder": "P1_beef",
        "name": "Kualitas daging sapi",
        "dataset": "Dataset for electronic nose from various beef cuts",
        "source_doc": "Documents.pdf",
        "channels": "11 kanal sensor",
        "axis": "menit; interval nominal 1 menit",
        "goal": "Menguji hubungan pola respons sensor terhadap kelas kualitas dan total viable count (TVC) pada 12 potongan daging sapi.",
        "method": "Sinyal mentah dibandingkan dengan moving average (MA 15 dan MA 61 sampel) serta Savitzky–Golay (jendela 11, orde 2). Fitur dihitung dari cuplikan setiap 10 menit. Klasifikasi LDA dan regresi Ridge untuk TVC dievaluasi leave-one-cut-out; satu potongan utuh ditahan pada setiap fold.",
        "discussion": "Akurasi mentah, MA15, MA61, dan SG11 hampir sama (sekitar 0,757); balanced accuracy sekitar 0,582. Perataan tidak meningkatkan pemisahan kelas secara berarti. Regresi TVC terbaik pada data mentah (R² 0,411; MAE 0,609), sedangkan MA15 memberi R² 0,381 dan MAE 0,616. Ini menunjukkan bahwa perataan berlebihan dapat menghilangkan variasi informatif, khususnya tren lambat yang berkaitan dengan pembusukan.",
        "limitations": "Hanya 12 potongan yang menjadi kelompok independen; sebaran akurasi antarpotongan sekitar 0,08. Skor tidak boleh dianggap sebagai jaminan generalisasi ke daging, sensor, atau kondisi penyimpanan lain. Deteksi transisi mengikuti label target dan sampling evaluasi 10 menit, sehingga resolusi waktu deteksi terbatas.",
        "conclusion": "Validasi leave-one-cut-out menunjukkan performa klasifikasi sekitar 75,7%, tetapi balanced accuracy lebih rendah akibat ketidakseimbangan/kemiripan kelas. Regresi TVC tidak membaik dengan MA. Gunakan hasil ini sebagai bukti eksploratif bahwa respons sensor membawa informasi kualitas, bukan sebagai sistem ukur TVC siap pakai.",
        "main_figure": "filter_and_spectrum.png",
        "secondary_figure": "confusion_matrix.png",
    },
    "P2": {
        "folder": "P2_pork",
        "name": "Klasifikasi komposisi daging babi",
        "dataset": "The dataset for pork adulteration from electronic nose system",
        "source_doc": "Documents.pdf",
        "channels": "10 kanal (8 sensor gas, suhu, kelembapan)",
        "axis": "detik; 60 sampel per rekaman",
        "goal": "Mengevaluasi klasifikasi tujuh kode komposisi sumber dari pola sensor multi-kanal, serta membandingkan pemfilteran dan dither sintetis.",
        "method": "Fitur temporal dan spektral dibandingkan pada sinyal mentah, MA(11), dan SG(11,2). LDA dengan shrinkage dan k-NN (k=5) menggunakan stratified 5-fold. Dither Gaussian ber-seed 42 ditambahkan hanya ke rekaman uji dan tidak memasukkan salinan bising ke data latih. DFT 64 dibandingkan dengan zero-padding 1024 dan jendela rectangular/Hann.",
        "discussion": "MA11+LDA mencapai akurasi 0,936 dan macro-F1 0,934, dibandingkan raw+LDA 0,912 dan SG11+LDA 0,917. k-NN lebih rendah daripada LDA pada semua representasi yang diuji. Uji dither menunjukkan perubahan kecil pada skor, bukan bukti ketahanan pada noise lapangan. DFT zero-padding memperhalus grid tampilan tetapi tidak menambah panjang observasi atau resolusi fisik.",
        "limitations": "Kode kelas S000–S100 dipertahankan sesuai sumber; artinya tidak ditafsirkan menjadi persentase karena dokumentasi tidak cukup konsisten. Nomor ulangan tidak dipakai sebagai kelompok independen yang terverifikasi, sehingga validasi berstrata dapat optimistis bila ulangan berbagi kondisi eksperimen.",
        "conclusion": "Dalam validasi berstrata yang tersedia, MA11+LDA merupakan kombinasi terbaik (akurasi 93,6%). Perbedaan dengan raw dan SG kecil, sehingga keuntungan pemfilteran harus diuji pada pembagian batch independen sebelum dijadikan klaim generalisasi.",
        "main_figure": "filter_and_spectrum.png",
        "secondary_figure": "dft_window_padding.png",
    },
    "P3": {
        "folder": "P3_explosives",
        "name": "Klasifikasi sinyal sensor MOX",
        "dataset": "Mixed explosives dataset (label biner sumber)",
        "source_doc": "Documents.pdf",
        "channels": "6 kanal",
        "axis": "detik; data sumber 300 sampel",
        "goal": "Menguji pengaruh panjang observasi dan pemfilteran terhadap klasifikasi biner berdasarkan label sumber. Analisis dibatasi pada kinerja pemrosesan sinyal.",
        "method": "Prefix 30, 60, 120, dan 300 detik dievaluasi dengan LDA-shrinkage pada stratified 5-fold. Pembanding: mentah, SG(11,2), Butterworth orde 4 cutoff 0,03 Hz kausal, dan kompensasi orde satu c_hat[n]=y[n]+tau*dy/dt dengan tau tetap 6 s sesuai contoh modul. Derivatif hanya memakai sampel di prefix saat itu. Zero-phase hanya ditampilkan sebagai pembanding luring.",
        "discussion": "Akurasi prefix 30 detik untuk mentah dan SG sekitar 0,545, sementara Butterworth kausal sekitar 0,600; skor kompensasi dinamik dan durasi lain ditampilkan pada tabel hasil terukur. Kompensasi memakai tau tetap 6 s sebagai parameter ilustrasi modul, tidak ditaksir dari label uji. Prefix memastikan fitur tidak memakai sampel setelah waktu keputusan. Identitas asal data augmented tidak tersedia, sehingga CV tidak menjamin pemisahan sumber independen.",
        "limitations": "Tau sensor tidak ditaksir khusus dari rekaman ini; nilai tetap 6 s diambil dari contoh model orde satu modul dan merupakan asumsi eksperimen. Sumber augmented tidak menyediakan lineage untuk pemisahan sumber asli. Karena itu hasil stratified CV dapat terpengaruh contoh berkorelasi dan tidak menggantikan evaluasi independen.",
        "conclusion": "Pipeline kini menguji kompensasi dinamik orde satu pada tiap prefix dan melaporkan kurva akurasi terhadap waktu observasi. Hasil hanya membuktikan efek parameter tau=6 s pada data yang tersedia; validitas eksternal dibatasi lineage augmented yang tidak diketahui.",
        "main_figure": "filter_and_spectrum.png",
        "secondary_figure": "confusion_matrix.png",
    },
    "P4": {
        "folder": "P4_polymer",
        "name": "Analisis siklus respons sensor polimer",
        "dataset": "Multi-Task Spiking Neural Network for Simultaneous Vapor Recognition and Concentration Estimation",
        "source_doc": "Documents.pdf",
        "channels": "56 kanal",
        "axis": "detik; interval sumber 30 detik",
        "goal": "Mendeskripsikan siklus respons dan membandingkan dua detektor onset algoritmik pada data multi-kanal tanpa membuat label paparan yang tidak disediakan.",
        "method": "Rekaman 3800 × 56 dibagi menjadi 47 blok lengkap × 80 sampel; 40 sampel sisa dilaporkan terpisah. Kanal dihaluskan dengan SG(9,2). Detektor pertama memakai turunan SG dan ambang median + 4×MAD; pembanding memakai korelasi ternormalisasi dengan templat siklus pertama (ambang 0,8; jarak puncak minimum 40 sampel). PSD Welch dan STFT Hann(128), overlap 112, dihitung menggunakan interval sampel 30 detik.",
        "discussion": "Rata-rata hitungan turunan adalah 2,967 deteksi per kanal-siklus, sedangkan templat menghasilkan rata-rata 14,482 kecocokan per kanal pada seluruh rekaman. Angka tersebut menunjukkan perbedaan sensitivitas definisi detektor, bukan perbandingan akurasi karena tidak ada anotasi onset. Workbook hanya memiliki satu rekaman tanpa target uap atau konsentrasi.",
        "limitations": "Segmentasi 80 sampel per siklus mengikuti dokumentasi, tetapi tidak dapat diverifikasi dengan label dalam workbook; satu rekaman tidak mendukung validasi antar-siklus independen atau generalisasi. Klasifikasi dan regresi tidak dijalankan untuk mencegah label rekaan. Hasil korelasi sensitif terhadap pilihan templat dan ambang.",
        "conclusion": "Pipeline memisahkan 47 siklus lengkap dan membandingkan deteksi berbasis turunan dengan pencocokan templat secara terukur. Tidak tersedia dasar untuk menyatakan akurasi deteksi, mengenali uap, atau memperkirakan konsentrasi. Data tambahan dengan anotasi diperlukan.",
        "main_figure": "filter_and_spectrum.png",
        "secondary_figure": "stft.png",
    },
    "P5": {
        "folder": "P5_ob",
        "name": "Klasifikasi pola modulasi termal",
        "dataset": "Staircase thermal modulation artificial OB dataset",
        "source_doc": "dataset introduction.pdf",
        "channels": "30 sensor × 15 langkah tegangan = 450 nilai per rekaman",
        "axis": "tegangan V; bukan waktu",
        "goal": "Menguji diskriminasi 11 kelas pola sensor pada sweep tegangan, sambil mempertahankan makna sumbu tegangan.",
        "method": "Dibandingkan fitur mentah 450 nilai, SG(9,2) yang dihaluskan, serta turunan SG terhadap V dengan ΔV=0,2 V. Shrinkage LDA dievaluasi menggunakan stratified 5-fold. PCA pada fitur mentah dipakai hanya untuk visualisasi deskriptif; scaler untuk klasifikasi ditempatkan dalam pipeline fold.",
        "discussion": "Ketiga representasi mencapai akurasi, balanced accuracy, dan macro-F1 1,000 pada stratified 5-fold. Setiap kelas memiliki sembilan rekaman. Pemisahan sempurna pada ulangan acak menunjukkan kelas dalam dataset ini mudah dibedakan, tetapi bukan bukti generalisasi karena ID batch atau pengulangan independen tidak diverifikasi.",
        "limitations": "Setiap rekaman hanya 15 titik tegangan; estimasi turunan dan DFT sepanjang sweep memiliki resolusi terbatas. Sumbu adalah V, sehingga spektrum tidak dinyatakan dalam Hz. Validasi acak dapat menempatkan ulangan dari kondisi yang sama pada train dan test.",
        "conclusion": "Sinyal mentah, hasil SG, dan turunan per volt semuanya memisahkan 11 kelas pada validasi berstrata yang dilakukan. Kesimpulan ini dibatasi pada dataset yang tersedia; evaluasi batch/ulangan independen diperlukan sebelum klaim penggunaan di luar sampel.",
        "main_figure": "filter_and_spectrum.png",
        "secondary_figure": "confusion_matrix.png",
    },
    "P6": {
        "folder": "P6_calibration",
        "name": "Audit kualitas dan pergeseran antar-folder",
        "dataset": "Calibration chemicals selection for electronic noses based on Silhouette coefficient",
        "source_doc": None,
        "channels": "8 kanal sensor gas",
        "axis": "sampel berurutan; 301/419 rekaman memiliki sumbu waktu tidak seragam",
        "goal": "Mengaudit nilai ekstrem/dropout dan mengevaluasi generalisasi antar-folder sumber yang digunakan sebagai proxy batch, tanpa menganggap nama folder sebagai arti semantik batch.",
        "method": "Nilai <−1000, nilai tepat −5000, deret saturasi, dan sample-and-hold dihitung. Sinyal contoh dibandingkan dengan MA(7), median(7), Hampel(9,3σ), dan SG(11,2). Kelas kimia/konsentrasi diparsing hanya dari pola nama eksplisit. LDA diuji train-folder/test-folder dua arah dengan 42 kelas bersama; adaptasi offset referensi memisahkan rekaman referensi dari evaluasi.",
        "discussion": "378/419 rekaman (90,2%) memuat setidaknya satu nilai <−1000; 8/419 (1,91%) memuat −5000. Akurasi silang-folder satu arah hanya 0,029 pada 42 kelas. Referensi silhouette tinggi kadang meningkatkan hasil (contoh arah folder pertama 0,036 menjadi 0,067), tetapi pada arah sebaliknya skor menurun. Koreksi sederhana tidak konsisten mengatasi domain shift.",
        "limitations": "Nama folder hanya metadata sumber, tidak diverifikasi sebagai batch dengan protokol yang setara; nama bahan kimia adalah kode filename, tidak diterjemahkan menjadi identitas kimia. Audit 419 file berbeda dari 418 acuan modul. Label kelas 42-way dan pergeseran antar-folder menyebabkan kinerja rendah; sensitivitas terhadap nilai ekstrem tidak boleh disamakan dengan validasi sensor terkalibrasi.",
        "conclusion": "Masalah kualitas data dan pergeseran antar-folder bersifat dominan. Skor lintas-folder yang rendah menunjukkan klasifikator tidak berpindah langsung antar-kumpulan. Adaptasi referensi perlu desain eksperimen yang lebih kuat dan tidak dapat dinyatakan berhasil secara umum.",
        "main_figure": "filter_and_spectrum.png",
        "secondary_figure": "batch_confusion_matrix.png",
    },
    "P7": {
        "folder": "P7_nh3h2",
        "name": "Regresi konsentrasi NH3 dan H2",
        "dataset": "NH3H2 Gas mixture dataset for Electronic Nose system",
        "source_doc": "Documents.pdf",
        "channels": "10 fitur sensor; target Gas A dan Gas B",
        "axis": "indeks sampel; frekuensi fisik tidak diklaim",
        "goal": "Memperkirakan konsentrasi NH3 dan H2 dari respons sensor campuran dengan split berdasarkan campuran konsentrasi.",
        "method": "Sebanyak 35 campuran dievaluasi leave-one-concentration-mixture-out. Dibandingkan sinyal mentah, MA, dan SG(21,2). Fitur dua-gas dipetakan ke regresi Ridge multi-output; StandardScaler dipasang ulang hanya pada data latih tiap fold. Residual 2,5/50/97,5 persentil dilaporkan deskriptif. Uji noise/drift sintetis memakai seed tetap dan parameter yang tercatat.",
        "discussion": "SG(21,2) memberi R² 0,985 dan RMSE 12,16 ppm untuk NH3, serta R² 0,992 dan RMSE 9,245 ppm untuk H2 pada hasil leave-one-mixture-out. Skor tersebut tinggi dalam 35 campuran yang tersedia; interval residual bersifat deskriptif dan tidak mewakili interval populasi. Efek perturbasi sintetis harus dibaca sesuai besar noise/drift yang ditetapkan.",
        "limitations": "Jumlah campuran hanya 35 dan label konsentrasi mencakup domain pengukuran dataset. Sumbu waktu fisik tidak diketahui, maka frekuensi tidak diberi satuan Hz. Kinerja tidak membuktikan akurasi pada campuran gas, sensor, atau lingkungan berbeda.",
        "conclusion": "Regresi Ridge dengan SG menunjukkan hubungan prediksi yang kuat pada campuran yang ditahan. Split berdasarkan campuran mengurangi kebocoran sampel dalam satu campuran. Pengujian eksternal dan kalibrasi terpisah masih diperlukan untuk penggunaan praktis.",
        "main_figure": "regression_predictions.png",
        "secondary_figure": "mixture_spectra.png",
    },
    "P8": {
        "folder": "P8_fruit",
        "name": "Klasifikasi kualitas buah dan sayuran dengan gas–NIR",
        "dataset": "MOS-Based Gas and NIR Spectral Sensors Data for Quality Analysis of Fruits and Vegetables",
        "source_doc": "Documentation.pdf",
        "channels": "3 sensor gas dan AS7263 NIR enam pita",
        "axis": "timestamp UTC tidak seragam; fitur gas dalam waktu, NIR sebagai spektrum optik",
        "goal": "Menggabungkan sensor gas dan NIR hanya ketika objek dan tanggal UTC cocok, lalu membandingkan gas-only, NIR-only dan fusi.",
        "method": "Timestamp diubah ke detik UTC yang benar, kemudian setiap deret dipisahkan per hari UTC. Join mensyaratkan komoditas, object ID dan tanggal yang sama; feed_id dilaporkan per sensor tetapi tidak dipakai sebagai kunci lintas feed. Fitur gas adalah median, rentang kuantil, MAD, dan simpangan baku harian; NIR menggunakan median dan rentang per pita. Tidak ada interpolasi atau FFT. Label harian memakai modus label sumber dan konflik/tie dikeluarkan. 1-NN dengan scaling fold-wise dievaluasi leave-one-object-out.",
        "discussion": "Dari 69 objek terdapat 856 sesi-hari dengan semua sensor cocok; 836 sesi berlabel dan tidak ambigu dari 69 objek masuk evaluasi. Fusi menghasilkan akurasi 0,754, balanced accuracy 0,661, macro-F1 0,657; NIR-only macro-F1 0,608 dan gas-only 0,506. Hasil menunjukkan manfaat gabungan pada split objek ini, dengan variasi antarobjek yang cukup besar.",
        "limitations": "Label sumber terdiri dari Ripe, Rotten, Intermediate fresh, Unripe, dan Fresh; tidak sama dengan klasifikasi tiga kelas sederhana pada rubrik. Kelas tidak seimbang; beberapa objek memiliki banyak tanggal sehingga jumlah sesi tidak sama dengan jumlah unit independen. Hasil tetap eksploratif dan matching tanggal tidak membuktikan waktu pengukuran antar-feed identik.",
        "conclusion": "Pencocokan tanggal dan objek menghasilkan pipeline yang menghindari FFT/interpolasi pada waktu tidak seragam. Fusi mengungguli dua set fitur tunggal pada leave-one-object-out yang diukur. Dataset, kelas sumber, dan jumlah objek membatasi generalisasi; model belum menjadi klasifikator mutu siap pakai.",
        "main_figure": "timestamp_gap_distribution.png",
        "secondary_figure": "confusion_matrix.png",
    },
}


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _metric_rows(project: str, metrics: dict[str, Any]) -> tuple[list[str], list[list[str]]]:
    def fmt(value: Any, digits: int = 3) -> str:
        return "—" if value is None else f"{value:.{digits}f}" if isinstance(value, float) else str(value)

    if project == "P1":
        rows = [[name, fmt(v["accuracy"]), fmt(v["balanced_accuracy"]), fmt(v["macro_f1"])] for name, v in metrics["filters"].items()]
        return ["Input", "Akurasi", "Balanced acc.", "Macro-F1"], rows
    if project == "P2":
        rows = [
            [representation, model, fmt(scores["accuracy"]), fmt(scores["macro_f1"])]
            for representation, models in metrics["features"].items()
            for model, scores in models.items()
        ]
        rows.append(["MA11 + dither", "LDA (uji berpasangan)", fmt(metrics["dither_test"]["accuracy"]), fmt(metrics["dither_test"]["macro_f1"])])
        return ["Fitur", "Model", "Akurasi", "Macro-F1"], rows
    if project == "P3":
        rows = [
            [f"{duration} s", method, fmt(scores["accuracy"]), fmt(scores["macro_f1"])]
            for duration, methods in metrics["prefix_seconds"].items()
            for method, scores in methods.items()
        ]
        return ["Prefix", "Metode", "Akurasi", "Macro-F1"], rows
    if project == "P4":
        tc = metrics["template_correlation"]
        rows = [
            ["Sampel rekaman", str(metrics["recording_samples"])],
            ["Kanal", str(metrics["channels"])],
            ["Siklus lengkap", str(metrics["complete_cycles"])],
            ["Sampel sisa", str(metrics["trailing_samples_excluded_from_cycle_analysis"])],
            ["Deteksi turunan / kanal-siklus", fmt(metrics["mean_onsets_per_channel_cycle"])],
            ["Pencocokan templat / kanal", fmt(tc["mean_matches_per_channel"])],
            ["Ambang korelasi templat", fmt(tc["normalized_correlation_threshold"])],
            ["Klasifikasi/regresi", "Tidak dijalankan: target tidak tersedia"],
        ]
        return ["Ukuran", "Hasil terukur"], rows
    if project == "P5":
        rows = [[name, fmt(v["accuracy"]), fmt(v["balanced_accuracy"]), fmt(v["macro_f1"])] for name, v in metrics["features"].items()]
        return ["Representasi", "Akurasi", "Balanced acc.", "Macro-F1"], rows
    if project == "P6":
        batch = metrics["cross_folder_classification"].get("jiaozhdf_to_jiaozhun", {})
        rows = [
            ["Rekaman dengan nilai <−1000", f'{metrics["recordings_with_any_value_below_minus_1000"]}/419 ({100*metrics["fraction_recordings_with_any_value_below_minus_1000"]:.1f}%)'],
            ["Rekaman dengan nilai −5000", f'{metrics["recordings_with_exact_minus5000"]}/419 ({100*metrics["fraction_recordings_with_exact_minus5000"]:.2f}%)'],
            ["Folder sumber", str(metrics["batch_folder_counts"])],
            ["Kelas bersama", str(batch.get("shared_joint_classes", "n/a"))],
            ["LDA lintas-folder accuracy", fmt(batch.get("accuracy"))],
            ["Silhouette sample-and-hold fraction", fmt(metrics["sample_hold_fraction_all_channels"])],
        ]
        return ["Audit/evaluasi", "Hasil terukur"], rows
    if project == "P7":
        rows = [
            [filter_name, gas, fmt(v["R2"]), fmt(v["RMSE_ppm"], 2), fmt(v["MAE_ppm"], 2)]
            for filter_name, gases in metrics["metrics_by_filter"].items()
            for gas, v in gases.items()
        ]
        return ["Filter", "Target", "R²", "RMSE ppm", "MAE ppm"], rows
    rows = [
        [modality, fmt(v["accuracy"]), fmt(v["balanced_accuracy"]), fmt(v["macro_f1"])]
        for modality, v in metrics["classification"].items()
    ]
    rows.extend([
        ["Sesi-hari cocok", str(metrics["common_object_day_sessions"]), "—", "—"],
        ["Sesi berlabel dievaluasi", str(metrics["labeled_object_day_sessions_with_full_modalities"]), "—", "—"],
    ])
    return ["Fitur", "Akurasi", "Balanced acc.", "Macro-F1"], rows


def _add_page_title(doc: Document, title: str) -> None:
    p = doc.add_paragraph()
    p.style = "Heading 1"
    p.add_run(title)


def _add_paragraph(doc: Document, text: str, *, style: str | None = None) -> None:
    para = doc.add_paragraph(style=style)
    para.paragraph_format.space_after = Pt(6)
    para.paragraph_format.line_spacing = 1.08
    para.add_run(text)


def _add_table(doc: Document, headers: list[str], rows: list[list[str]], widths: list[float] | None = None) -> None:
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.autofit = False
    for i, text in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = text
        if widths:
            cell.width = Inches(widths[i])
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.size = Pt(8)
            run.font.color.rgb = RGBColor(255, 255, 255)
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        shade = OxmlElement("w:shd")
        shade.set(qn("w:fill"), "24476B")
        cell._tc.get_or_add_tcPr().append(shade)
    for row_values in rows:
        cells = table.add_row().cells
        for i, value in enumerate(row_values):
            cells[i].text = str(value)
            cells[i].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if widths:
                cells[i].width = Inches(widths[i])
            for paragraph in cells[i].paragraphs:
                paragraph.paragraph_format.space_after = Pt(1)
                for run in paragraph.runs:
                    run.font.size = Pt(7.5)
    doc.add_paragraph().paragraph_format.space_after = Pt(1)


def _add_figure(doc: Document, path: Path, caption: str, *, height: float = 3.1) -> None:
    if not path.is_file():
        _add_paragraph(doc, f"Gambar tidak tersedia pada output: {path.name}")
        return
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(str(path), width=Inches(6.7), height=Inches(height))
    cap = doc.add_paragraph(caption)
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_after = Pt(4)
    for run in cap.runs:
        run.italic = True
        run.font.size = Pt(8)


def _page_one(doc: Document, project: str, info: dict[str, Any], metrics: dict[str, Any], audit: dict[str, Any]) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(42)
    run = p.add_run("LAPORAN TEKNIS PENGOLAHAN SINYAL")
    run.bold = True
    run.font.size = Pt(18)
    run.font.color.rgb = RGBColor(36, 71, 107)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(f"{project} — {info['name']}")
    run.bold = True
    run.font.size = Pt(16)
    p = doc.add_paragraph(info["dataset"])
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(24)
    for run in p.runs:
        run.italic = True
        run.font.size = Pt(10)
    _add_paragraph(doc, "Nama: ____________________________________    NIM: __________________")
    _add_paragraph(doc, "Program/Kelas: ____________________________    Tanggal: ______________")
    _add_page_title(doc, "Ringkasan")
    _add_paragraph(doc, info["goal"])
    _add_paragraph(doc, info["discussion"])
    _add_paragraph(doc, f"Data sumber memuat {audit.get('recordings_observed', 'n/a')} rekaman/deret, median {audit.get('median_samples', 'n/a')} sampel per rekaman, dan {info['channels']}. Hasil berasal dari eksekusi lokal aktual; tidak ada angka eksperimen yang dibuat untuk laporan.")
    _add_paragraph(doc, f"Kata kunci: sensor gas, pengolahan sinyal digital, {info['name'].lower()}, validasi.")
    _add_paragraph(doc, f"Waktu komputasi pipeline terakhir: {metrics.get('runtime_seconds', 'n/a')} detik; seed tetap 42 digunakan pada prosedur yang memerlukan pengacakan.")


def _page_two(doc: Document, project: str, info: dict[str, Any], audit: dict[str, Any], metrics: dict[str, Any]) -> None:
    _add_page_title(doc, "1. Data, provenance, dan satuan")
    _add_paragraph(doc, f"Sumber eksperimen adalah dataset lokal “{info['dataset']}”. Loader membaca data tanpa mengubah file mentah. Inventaris awal tersimpan pada outputs/audit/dataset_summary.csv dan ringkasan loader pada outputs/audit/loader_summary.json.")
    rows = [
        ["Rekaman/seri hasil audit", str(audit.get("recordings_observed", "n/a"))],
        ["Jumlah sampel median", str(audit.get("median_samples", "n/a"))],
        ["Kanal dan orientasi", info["channels"]],
        ["Sumbu/unit", info["axis"]],
        ["Jumlah nilai NaN", str(audit.get("nan_values", "n/a"))],
        ["Jumlah nilai tak hingga", str(audit.get("infinite_values", "n/a"))],
        ["Rekaman dengan sumbu waktu tak seragam", str(audit.get("recordings_with_irregular_time_axis", "n/a"))],
        ["Label sumber", json.dumps(metrics.get("class_counts", metrics.get("label_counts", {})), ensure_ascii=False)],
    ]
    _add_table(doc, ["Aspek audit", "Hasil"], rows, [2.4, 4.3])
    _add_paragraph(doc, f"Tujuan analisis: {info['goal']}")
    _add_paragraph(doc, "Satuan sumbu dipertahankan sesuai dokumentasi: tegangan pada proyek OB tidak diubah menjadi detik; data NH3/H2 yang tidak memiliki frekuensi sampling fisik tidak diberi label Hz; deret buah dipertahankan pada timestamp UTC dan diproses per sesi harian.")
    _add_paragraph(doc, "Catatan pelabelan dan audit: " + info["limitations"])
    _add_paragraph(doc, "Data sumber dan dokumentasi dataset tidak diunggah atau dikirim ke layanan eksternal. Untuk dataset yang tidak menyertakan PDF dokumentasi terpisah, interpretasi dibatasi pada nama file, metadata loader, dan catatan audit lokal.")


def _page_three(doc: Document, project: str, info: dict[str, Any]) -> None:
    _add_page_title(doc, "2. Landasan teori")
    _add_paragraph(doc, "Sinyal diskrit x[n] merepresentasikan pengamatan sensor pada indeks sampel. Sistem linear tak berubah waktu dengan respons impuls h[n] menghasilkan konvolusi:")
    _add_paragraph(doc, "y[n] = (x*h)[n] = Σₖ x[k] h[n−k].", style="Quote")
    _add_paragraph(doc, "Moving average panjang M adalah FIR dengan h[k]=1/M untuk 0≤k<M. Filter ini meredam variasi cepat, tetapi dapat menghaluskan transisi dan membuang dinamika yang berhubungan dengan analit. Savitzky–Golay memperoleh polinomial kuadrat lokal dengan least squares; estimasi turunan bergantung pada jarak sumbu Δ.")
    _add_paragraph(doc, "Representasi frekuensi untuk N sampel diberikan oleh X[k]=Σₙ₌₀ᴺ⁻¹ x[n]e^(−j2πkn/N), dengan jarak bin Δf=fs/N hanya bila fs diketahui. Window Hann mengurangi leakage pada tepi segmen; zero-padding menambah kerapatan grid, bukan resolusi fisik. FFT hanya digunakan pada sumbu sampling yang sesuai; proyek dengan waktu tidak seragam memakai statistik waktu-domain.")
    _add_paragraph(doc, "Klasifikasi dievaluasi dengan akurasi = jumlah prediksi benar / N, balanced accuracy = rata-rata recall kelas, dan macro-F1 = rata-rata F1 per kelas. Untuk regresi digunakan R², RMSE = √mean((y−ŷ)²), dan MAE = mean(|y−ŷ|). Metrik dihitung dari prediksi out-of-fold atau fold yang dinyatakan.")
    _add_paragraph(doc, "Validasi berkelompok menahan unit eksperimen yang sama dari train dan test. Jika unit sumber (batch, ulangan, atau lineage augmented) tidak tersedia, stratified CV hanya mengukur pemisahan dalam kumpulan data yang diamati dan batas ini harus dijelaskan.")
    _add_paragraph(doc, f"Aplikasi teori pada {project}: {info['method']}")


def _page_four(doc: Document, project: str, info: dict[str, Any], metrics: dict[str, Any]) -> None:
    _add_page_title(doc, "3. Metode dan rancangan validasi")
    _add_paragraph(doc, info["method"])
    _add_paragraph(doc, "Urutan kerja yang direproduksi: pemeriksaan format/sumbu dan label; pemilihan kanal atau kelompok fitur; transformasi/filter per rekaman; pembentukan fitur; validasi sesuai unit eksperimen; perhitungan metrik dan penyimpanan tabel/gambar/JSON. Parameter dan nama metode yang tercatat pada metrics.json menjadi sumber angka laporan.")
    if project == "P1":
        _add_paragraph(doc, "Untuk setiap fold, seluruh cut yang sama hanya muncul di satu sisi. TVC dianalisis terpisah dari kelas kualitas. Deteksi transisi membandingkan prediksi pertama yang cocok dengan label baru pada grid 10 menit; keterlambatan diukur dari batas label sumber.")
    elif project == "P2":
        _add_paragraph(doc, f"Jumlah per kelas: {json.dumps(metrics['class_counts'], ensure_ascii=False)}. StandardScaler ditempatkan di dalam pipeline klasifikasi. Stratifikasi menjaga proporsi kode kelas pada lima fold, tetapi tidak membentuk fold independen berdasarkan nomor ulangan yang belum tervalidasi.")
    elif project == "P3":
        _add_paragraph(doc, "Fitur prefix dihitung hanya dari sampel pertama sesuai durasi, tanpa memakai bagian sesudah titik prediksi. Kompensasi orde satu memakai tau tetap 6 s sesuai contoh parameter modul; tau bukan hasil estimasi dari data uji. Butterworth kausal digunakan untuk simulasi daring; zero-phase hanya pembanding visual.")
    elif project == "P4":
        _add_paragraph(doc, "Analisis berhenti pada deskripsi sinyal dan perbandingan algoritma. Tidak ada klasifikasi/regresi sebab dataset hanya satu workbook tanpa label uap/konsentrasi. Templat berasal dari siklus lengkap pertama, jadi tidak digunakan sebagai ground truth.")
    elif project == "P5":
        _add_paragraph(doc, "Lima fold berstrata menjaga sembilan contoh per kelas secara keseluruhan. PCA dihitung untuk visualisasi eksploratif, bukan untuk melatih atau memilih model. Tidak tersedia penanda batch untuk menahan semua ulangan dari satu kondisi.")
    elif project == "P6":
        _add_paragraph(doc, "Klasifikasi lintas-folder dilaporkan sebagai domain shift memakai label yang diparsing dari filename, bukan identitas kimia yang dipastikan. Dalam adaptasi referensi, rekaman referensi dipisahkan dari rekaman evaluasi; performa arah balik juga diperiksa.")
    elif project == "P7":
        _add_paragraph(doc, "Leave-one-mixture-out memastikan 1501 titik dari campuran yang sama tidak tersebar antara latih dan uji. StandardScaler di-fit ulang pada fold latih. Persentil residual adalah ringkasan deskriptif dari 35 campuran.")
    else:
        _add_paragraph(doc, "Validasi leave-one-object-out menahan seluruh tanggal dari satu objek dalam fold yang sama, sehingga sesi berulang objek tersebut tidak menjadi contoh latih bagi objek uji. Feed ID dicatat, tetapi tanggal UTC digunakan untuk pencocokan sensor lintas feed.")
    _add_paragraph(doc, f"Rekaman yang dianalisis: {metrics.get('recordings', metrics.get('mixtures', metrics.get('recordings_processed', metrics.get('objects', 'n/a'))))}; durasi pipeline terukur {metrics.get('runtime_seconds', 'n/a')} detik.")


def _page_five(doc: Document, project: str, info: dict[str, Any], metrics: dict[str, Any]) -> None:
    _add_page_title(doc, "4. Hasil pengukuran")
    headers, rows = _metric_rows(project, metrics)
    widths = [1.35, 1.8, 1.7, 1.7] if len(headers) == 4 else None
    if len(headers) == 5:
        widths = [1.3, 1.5, 1.2, 1.3, 1.2]
    _add_table(doc, headers, rows, widths)
    if project == "P1":
        reg = metrics["TVC_regression"]
        _add_table(doc, ["Filter", "R² TVC", "MAE", "RMSE"], [[name, f'{v["R2"]:.3f}', f'{v["MAE"]:.3f}', f'{v["RMSE"]:.3f}'] for name, v in reg.items()], [1.5, 1.5, 1.5, 1.5])
    if project == "P8":
        _add_paragraph(doc, "Distribusi label sesi yang benar-benar dievaluasi: " + json.dumps(metrics.get("label_counts", {}), ensure_ascii=False))
    if project == "P6":
        adapt = metrics["cross_folder_classification"].get("reference_gas_adaptation", {})
        if adapt:
            direction = next(iter(adapt.values()))
            rows_adapt = [[name, value.get("reference_chemical_code", ""), f'{value["before"]["accuracy"]:.3f}', f'{value["after"]["accuracy"]:.3f}'] for name, value in direction.items()]
            _add_table(doc, ["Adaptasi", "Kode referensi", "Sebelum", "Sesudah"], rows_adapt, [1.6, 2, 1.4, 1.4])
    fig = ROOT / "outputs" / info["folder"] / info["main_figure"]
    _add_figure(doc, fig, f"Gambar {project}.1. Hasil/diagnostik utama yang dihasilkan dari data aktual.", height=3.0)
    _add_paragraph(doc, f"File sumber hasil numerik: outputs/{info['folder']}/metrics.json; tabel/fold dan data gambar tersedia di direktori output proyek.")


def _page_six(doc: Document, project: str, info: dict[str, Any], metrics: dict[str, Any]) -> None:
    _add_page_title(doc, "5. Pembahasan dan keterbatasan")
    _add_paragraph(doc, info["discussion"])
    _add_figure(doc, ROOT / "outputs" / info["folder"] / info["secondary_figure"], f"Gambar {project}.2. Matriks kebingungan, spektrum, atau diagnostik sesi sesuai proyek.", height=2.65)
    _add_paragraph(doc, "Interpretasi: metrik menggambarkan dataset, representasi fitur, dan rancangan split yang diuji saja. Macro-F1/balanced accuracy membantu menunjukkan performa kelas kecil; skor keseluruhan yang tinggi tidak meniadakan bias kelas. Variasi antar-fold atau kelompok digunakan sebagai ukuran ketidakpastian empiris, bukan interval kepercayaan populasi.")
    _add_paragraph(doc, "Keterbatasan spesifik: " + info["limitations"])
    _add_paragraph(doc, "Tidak ada data sintetik yang diperlakukan sebagai observasi sumber. Tidak dibuat label, waktu sampling, identitas sampel, maupun hasil yang tidak tercantum pada output. Data mentah dipertahankan read-only.")


def _page_seven(doc: Document, project: str, info: dict[str, Any], metrics: dict[str, Any]) -> None:
    _add_page_title(doc, "6. Kesimpulan dan reproduksibilitas")
    _add_paragraph(doc, info["conclusion"])
    _add_paragraph(doc, f"Kesimpulan utama untuk {project}: metode dengan skor tertinggi hanya berlaku pada split yang dilaporkan. Eksperimen lanjutan yang paling penting adalah validasi pada batch/objek independen, penambahan target ground truth bila tidak tersedia, dan pemeriksaan kestabilan pada data eksternal.")
    _add_paragraph(doc, "Perintah reproduksi dari root workspace:")
    _add_paragraph(doc, f".\\.venv\\Scripts\\python.exe scripts\\run_all.py --project {project}", style="Quote")
    _add_paragraph(doc, f"Artefak proyek: outputs/{info['folder']}/metrics.json, analysis.md, tabel CSV, dan grafik. Kode bersama DSP: python/enose_sps/dsp.py dan python/enose_sps/projects.py. Ringkasan eksekusi penuh tersimpan pada outputs/run_all_summary.json.")
    _add_page_title(doc, "Daftar pustaka")
    references = [
        "Modul SPS Lanjut Pengolahan Sinyal E-Nose. Materi perkuliahan lokal, Bab 2–7 (salinan workspace).",
        f"{info['dataset']}. Dokumentasi dataset lokal: {info['source_doc'] or 'metadata dan berkas sumber; tidak ditemukan PDF dokumentasi tersendiri pada folder dataset.'}",
        "Oppenheim, A. V., Willsky, A. S., & Nawab, S. H. (1997). Signals and Systems (2nd ed.). Prentice Hall.",
        "Proakis, J. G., & Manolakis, D. G. (2007). Digital Signal Processing: Principles, Algorithms, and Applications (4th ed.). Pearson.",
        "Pedregosa, F. et al. (2011). Scikit-learn: Machine Learning in Python. Journal of Machine Learning Research, 12, 2825–2830.",
    ]
    for reference in references:
        _add_paragraph(doc, reference)
    _add_paragraph(doc, f"Perangkat lunak analisis: Python lokal; runtime yang tersimpan di metrik proyek adalah {metrics.get('runtime_seconds', 'n/a')} s. Identitas mahasiswa sengaja dibiarkan kosong untuk diisi pemilik tugas.")


def create_report(project: str) -> Path:
    info = PROJECTS[project]
    metrics_path = ROOT / "outputs" / info["folder"] / "metrics.json"
    metrics = _read_json(metrics_path)
    audit_items = _read_json(ROOT / "outputs" / "audit" / "loader_summary.json")
    dataset_id = {"P1": "beef", "P2": "pork", "P3": "explosives", "P4": "polymer", "P5": "ob", "P6": "calibration", "P7": "nh3h2", "P8": "fruit"}[project]
    audit = next(item for item in audit_items if item["dataset_id"] == dataset_id)

    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(0.58)
    section.bottom_margin = Inches(0.55)
    section.left_margin = Inches(0.67)
    section.right_margin = Inches(0.67)
    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(9.2)
    normal.paragraph_format.space_after = Pt(5)
    for style_name in ("Heading 1", "Heading 2"):
        style = doc.styles[style_name]
        style.font.name = "Arial"
        style.font.color.rgb = RGBColor(36, 71, 107)
    doc.styles["Heading 1"].font.size = Pt(15)
    doc.styles["Heading 1"].font.bold = True
    header = section.header.paragraphs[0]
    header.text = f"SPS • {project} • {info['name']}"
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    for run in header.runs:
        run.font.size = Pt(8)
        run.font.color.rgb = RGBColor(90, 100, 110)
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer.add_run("Tugas Pengolahan Sinyal Digital  |  Halaman ")
    field_run = footer.add_run()
    fld_char = OxmlElement("w:fldChar")
    fld_char.set(qn("w:fldCharType"), "begin")
    field_run._r.append(fld_char)
    instruction_run = footer.add_run()
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    instruction_run._r.append(instr)
    end_run = footer.add_run()
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    end_run._r.append(end)

    pages = [
        lambda: _page_one(doc, project, info, metrics, audit),
        lambda: _page_two(doc, project, info, audit, metrics),
        lambda: _page_three(doc, project, info),
        lambda: _page_four(doc, project, info, metrics),
        lambda: _page_five(doc, project, info, metrics),
        lambda: _page_six(doc, project, info, metrics),
        lambda: _page_seven(doc, project, info, metrics),
    ]
    for index, render in enumerate(pages):
        if index:
            doc.add_page_break()
        render()

    path = FINAL / f"{project}_{re.sub(r'[^A-Za-z0-9]+', '_', info['name']).strip('_')}.docx"
    doc.save(path)
    return path


def main() -> int:
    FINAL.mkdir(parents=True, exist_ok=True)
    outputs = [create_report(project) for project in PROJECTS]
    index = [
        "# Laporan akhir P1–P8",
        "",
        "Setiap laporan berbahasa Indonesia memuat tujuh bagian/halaman, hasil eksperimen aktual, ilustrasi output, pembahasan, batasan, kesimpulan, dan referensi.",
        "",
    ]
    for project, path in zip(PROJECTS, outputs):
        index.append(f"- {project}: [{path.stem}.docx](./{path.name}) · [{path.stem}.pdf](./{path.stem}.pdf)")
    (FINAL / "README.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    print(f"Generated {len(outputs)} DOCX reports in {FINAL}")
    for path in outputs:
        print(path.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
