from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import h5py
import numpy as np
import pandas as pd
import pymupdf

from enose_sps.loaders import read_numeric_table
from enose_sps.dataset_loaders import iter_recordings


DATASETS = {
    "beef": "Dataset for electronic nose from various beef cuts",
    "pork": "The dataset for pork adulteration from electronic nose system",
    "explosives": "Mixed explosives dataset",
    "polymer": "Multi-Task Spiking Neural Network for Simultaneous Vapor Recognition and Concentration Estimation",
    "ob": "Staircase thermal modulation artificial OB dataset",
    "calibration": "Calibration chemicals selection for electronic noses based on Silhouette coefficient",
    "nh3h2": "NH3H2 Gas mixture dataset for Electronic Nose system",
    "fruit": "MOS-Based Gas and NIR Spectral Sensors Data for Quality Analysis of Fruits and Vegetables",
}
IGNORED_PARTS = {"__MACOSX", ".idea", ".git", ".venv", "target"}
IGNORED_SUFFIXES = {".zip"}


def is_data_file(path: Path) -> bool:
    return not any(part in IGNORED_PARTS for part in path.parts) and not path.name.startswith("._") and path.suffix.lower() not in IGNORED_SUFFIXES


def numeric_stats(values: np.ndarray) -> dict[str, Any]:
    if values.size == 0:
        return {"nan_count": 0, "duplicate_rows": 0, "minimum": None, "maximum": None, "constant_columns": 0}
    finite = np.isfinite(values)
    complete = values[finite]
    return {
        "nan_count": int(values.size - finite.sum()),
        "duplicate_rows": int(len(values) - len(np.unique(values, axis=0))),
        "minimum": float(np.min(complete)) if complete.size else None,
        "maximum": float(np.max(complete)) if complete.size else None,
        "constant_columns": int(np.sum(np.nanmax(values, axis=0) == np.nanmin(values, axis=0))) if values.ndim == 2 and len(values) else 0,
    }


def inspect_delimited(path: Path) -> dict[str, Any]:
    if path.name == "binary_labels_augmented.txt":
        labels = [line.strip() for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
        return {"label_rows": len(labels), "label_counts": dict(Counter(labels)), "labels": sorted(set(labels)), "note": "categorical labels parsed in file order"}
    if any(part.lower() == "dataset" for part in path.parts) and path.suffix.lower() == ".txt":
        frame = pd.read_csv(path, sep=r"\s+", header=None, dtype=str, encoding="utf-8")
        numeric = frame.iloc[:, 5:51].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float) if frame.shape[1] >= 56 else np.empty((len(frame), 0))
        timestamps = pd.to_datetime(frame.iloc[:, 2] + " " + frame.iloc[:, 3], format="%Y/%m/%d %H:%M:%S", errors="coerce") if frame.shape[1] >= 56 else pd.Series(dtype="datetime64[ns]")
        return {
            "shape": [int(frame.shape[0]), int(frame.shape[1])],
            "numeric_channel_columns_zero_based": [5, 50],
            "numeric_channel_count": int(numeric.shape[1]),
            "valid_timestamp_rows": int(timestamps.notna().sum()),
            "timestamp_interval_median_s": float(timestamps.diff().dt.total_seconds().median()) if timestamps.notna().sum() > 1 else None,
            **numeric_stats(numeric),
            "trailing_metadata_preview": frame.iloc[0, 51:].tolist() if frame.shape[1] >= 56 and len(frame) else [],
        }
    headers, values = read_numeric_table(path)
    stats = numeric_stats(values)
    return {
        "shape": list(values.shape),
        "headers": headers,
        "numeric_rows": int(values.shape[0]),
        "numeric_columns": int(values.shape[1]),
        **stats,
        "note": "numeric rows parsed; axis and labels are not inferred",
    }


def inspect_csv(path: Path) -> dict[str, Any]:
    headers, _ = read_numeric_table(path)
    frame = pd.read_csv(path, header=0 if headers is not None else None, sep=None, engine="python")
    numeric = frame.select_dtypes(include="number").to_numpy(dtype=float)
    numeric_summary = numeric_stats(numeric) if numeric.shape[1] else None
    if numeric_summary:
        numeric_summary.pop("duplicate_rows", None)
    return {
        "shape": [int(frame.shape[0]), int(frame.shape[1])],
        "headers": [str(column) for column in frame.columns],
        "dtypes": {str(column): str(dtype) for column, dtype in frame.dtypes.items()},
        "missing_cells": int(frame.isna().sum().sum()),
        "duplicate_rows": int(frame.duplicated().sum()),
        "numeric_columns": int(numeric.shape[1]),
        "numeric_stats": numeric_summary,
        "preview": frame.head(3).fillna("").astype(str).values.tolist(),
    }


def inspect_excel(path: Path) -> dict[str, Any]:
    workbook: dict[str, Any] = {}
    with pd.ExcelFile(path) as book:
        for sheet_name in book.sheet_names:
            frame = pd.read_excel(book, sheet_name=sheet_name, header=None)
            numeric = frame.apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float)
            workbook[sheet_name] = {
                "shape": [int(frame.shape[0]), int(frame.shape[1])],
                "numeric_cells": int(np.isfinite(numeric).sum()),
                "non_numeric_or_missing_cells": int(numeric.size - np.isfinite(numeric).sum()),
                "duplicate_rows": int(frame.duplicated().sum()),
                "preview": frame.head(3).fillna("").astype(str).values.tolist(),
            }
    return {"sheets": workbook}


def inspect_hdf5(path: Path) -> dict[str, Any]:
    items: dict[str, Any] = {}
    with h5py.File(path, "r") as handle:
        def visitor(name: str, item: Any) -> None:
            if isinstance(item, h5py.Dataset):
                items[name] = {"shape": list(item.shape), "dtype": str(item.dtype)}
        handle.visititems(visitor)
    return {"datasets": items}


def inspect_pdf(path: Path) -> dict[str, Any]:
    with pymupdf.open(path) as document:
        pages = [page.get_text() for page in document]
    text = "\n".join(pages)
    out_dir = ROOT / "outputs" / "audit" / "documentation_text"
    out_dir.mkdir(parents=True, exist_ok=True)
    destination = out_dir / f"{path.parent.name[:48]}_{path.stem[:40]}.txt"
    destination.write_text(text, encoding="utf-8")
    return {"pages": len(pages), "extracted_characters": len(text), "text_file": str(destination.relative_to(ROOT))}


def inspect_file(path: Path) -> dict[str, Any]:
    suffix = path.suffix.lower()
    base: dict[str, Any] = {"file": str(path.relative_to(ROOT)), "suffix": suffix, "bytes": path.stat().st_size}
    try:
        if suffix == ".csv":
            base["inspection"] = inspect_csv(path)
        elif suffix == ".txt":
            base["inspection"] = inspect_delimited(path)
        elif suffix == ".xlsx":
            base["inspection"] = inspect_excel(path)
        elif suffix in {".h5", ".hdf5"}:
            base["inspection"] = inspect_hdf5(path)
        elif suffix == ".pdf":
            base["inspection"] = inspect_pdf(path)
        elif suffix == ".py":
            base["inspection"] = {"note": "code listed only; not executed"}
        else:
            base["inspection"] = {"note": "file listed; format not parsed"}
    except Exception as error:
        base["error"] = f"{type(error).__name__}: {error}"
    return base


def summarize_dataset(dataset_id: str, folder: Path, files: list[Path], records: list[dict[str, Any]]) -> dict[str, Any]:
    data_files = [record for record in records if Path(record["file"]).suffix.lower() in {".csv", ".txt", ".xlsx", ".h5", ".hdf5"}]
    csv_count = sum(Path(record["file"]).suffix.lower() == ".csv" for record in data_files)
    txt_count = sum(Path(record["file"]).suffix.lower() == ".txt" for record in data_files)
    excel_count = sum(Path(record["file"]).suffix.lower() == ".xlsx" for record in data_files)
    h5_count = sum(Path(record["file"]).suffix.lower() in {".h5", ".hdf5"} for record in data_files)
    errors = [record for record in records if "error" in record]
    numeric_rows = 0
    observed_shapes: list[str] = []
    for record in data_files:
        inspection = record.get("inspection", {})
        if "shape" in inspection:
            shape = inspection["shape"]
            observed_shapes.append("x".join(str(item) for item in shape))
            numeric_rows += int(shape[0])
        elif "sheets" in inspection:
            for sheet in inspection["sheets"].values():
                shape = sheet["shape"]
                observed_shapes.append("x".join(str(item) for item in shape))
                numeric_rows += int(shape[0])
        elif "datasets" in inspection:
            for dataset in inspection["datasets"].values():
                shape = dataset["shape"]
                observed_shapes.append("x".join(str(item) for item in shape))
                numeric_rows += int(shape[0])
    shapes = Counter(observed_shapes)
    return {
        "dataset_id": dataset_id,
        "folder": str(folder.relative_to(ROOT)),
        "files_total": len(files),
        "csv_files": csv_count,
        "txt_files": txt_count,
        "xlsx_files": excel_count,
        "hdf5_files": h5_count,
        "parse_errors": len(errors),
        "parse_error_files": [item["file"] for item in errors],
        "tabular_rows_or_hdf5_shapes": numeric_rows,
        "observed_shape_frequency": dict(shapes.most_common(10)),
        "reference_counts_from_readme_not_verified": {"beef": 12, "pork": 420, "explosives": 420, "polymer": 1, "ob": 99, "calibration": 418, "nh3h2": 35, "fruit": 276}.get(dataset_id),
    }


def summarize_loader(dataset_id: str) -> dict[str, Any]:
    expected = {"beef": 12, "pork": 420, "explosives": 420, "polymer": 1, "ob": 99, "calibration": 418, "nh3h2": 35, "fruit": 276}[dataset_id]
    lengths: list[int] = []
    channels: Counter[int] = Counter()
    axis_units: Counter[str] = Counter()
    label_counts: Counter[str] = Counter()
    nan_values = 0
    infinite_values = 0
    values_below_minus_1000 = 0
    values_equal_minus_5000 = 0
    recordings_below_minus_1000 = 0
    recordings_equal_minus_5000 = 0
    recordings_with_irregular_time_axis = 0
    recording_count = 0
    for recording in iter_recordings(ROOT, dataset_id):
        recording_count += 1
        lengths.append(int(len(recording.axis)))
        channels[recording.values.shape[1]] += 1
        axis_units[recording.axis_unit] += 1
        if recording.label is not None:
            label_counts[recording.label] += 1
        if recording.axis_unit == "s" and len(recording.axis) > 2:
            intervals = np.diff(recording.axis)
            recordings_with_irregular_time_axis += not np.allclose(intervals, intervals[0], rtol=0, atol=1e-6)
        nan_values += int(np.isnan(recording.values).sum())
        infinite_values += int(np.isinf(recording.values).sum())
        below = int(np.sum(recording.values < -1000))
        saturated = int(np.sum(recording.values == -5000))
        values_below_minus_1000 += below
        values_equal_minus_5000 += saturated
        recordings_below_minus_1000 += below > 0
        recordings_equal_minus_5000 += saturated > 0
    return {
        "dataset_id": dataset_id,
        "recordings_observed": recording_count,
        "recordings_reference_readme_unverified": expected,
        "difference_observed_minus_reference": recording_count - expected,
        "median_samples": int(np.median(lengths)) if lengths else None,
        "channel_count_frequency": dict(channels),
        "axis_unit_recording_counts": dict(axis_units),
        "recordings_with_irregular_time_axis": int(recordings_with_irregular_time_axis),
        "label_recording_counts": dict(label_counts),
        "nan_values": nan_values,
        "infinite_values": infinite_values,
        "recordings_with_value_below_minus_1000": recordings_below_minus_1000,
        "fraction_recordings_with_value_below_minus_1000": recordings_below_minus_1000 / recording_count if recording_count else None,
        "values_below_minus_1000": values_below_minus_1000,
        "recordings_with_value_equal_minus_5000": recordings_equal_minus_5000,
        "fraction_recordings_with_value_equal_minus_5000": recordings_equal_minus_5000 / recording_count if recording_count else None,
        "values_equal_minus_5000": values_equal_minus_5000,
    }


def main() -> int:
    started = time.perf_counter()
    data_root = ROOT / "Datasets"
    output = ROOT / "outputs" / "audit"
    output.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    summaries: list[dict[str, Any]] = []
    loader_summaries: list[dict[str, Any]] = []

    for dataset_id, folder_name in DATASETS.items():
        folder = data_root / folder_name
        if not folder.is_dir():
            summaries.append({"dataset_id": dataset_id, "folder": str(folder.relative_to(ROOT)), "status": "MISSING"})
            continue
        files = sorted(path for path in folder.rglob("*") if path.is_file() and is_data_file(path))
        inspected = [inspect_file(path) for path in files]
        records.extend(inspected)
        summaries.append(summarize_dataset(dataset_id, folder, files, inspected))
        try:
            loader_summaries.append(summarize_loader(dataset_id))
        except Exception as error:
            loader_summaries.append({"dataset_id": dataset_id, "loader_error": f"{type(error).__name__}: {error}"})

    module_pdf = ROOT / "Modul_SPS_Lanjut_Pengolahan_Sinyal_ENose.pdf"
    if module_pdf.is_file():
        records.append({"file": str(module_pdf.relative_to(ROOT)), "suffix": ".pdf", "bytes": module_pdf.stat().st_size, "inspection": inspect_pdf(module_pdf)})

    details_path = output / "file_inventory.json"
    details_path.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
    summary_path = output / "dataset_summary.csv"
    columns = ["dataset_id", "folder", "files_total", "csv_files", "txt_files", "xlsx_files", "hdf5_files", "parse_errors", "tabular_rows_or_hdf5_shapes", "reference_counts_from_readme_not_verified"]
    with summary_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(summaries)

    loader_path = output / "loader_summary.json"
    loader_path.write_text(json.dumps(loader_summaries, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [
        "# Dataset audit (automated inventory)",
        "",
        "Raw dataset files were opened read-only. Bundled Python code was listed but never executed.",
        "Reference counts are copied from README and are explicitly not treated as verified measurements.",
        "Delimited numeric parsing is structural only; it does not infer axis units, labels, sensor order, or sampling frequency.",
        "Loader counts and signal statistics are computed by iterating the implemented local loaders; reference differences are not auto-corrected.",
        "",
        "| ID | Files | CSV | TXT | XLSX | HDF5 | Parse errors | Tabular rows / HDF5 shapes | Reference count (unverified) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for item in summaries:
        lines.append("| {dataset_id} | {files_total} | {csv_files} | {txt_files} | {xlsx_files} | {hdf5_files} | {parse_errors} | {tabular_rows_or_hdf5_shapes} | {reference_counts_from_readme_not_verified} |".format(**{key: item.get(key, "") for key in ["dataset_id", "files_total", "csv_files", "txt_files", "xlsx_files", "hdf5_files", "parse_errors", "tabular_rows_or_hdf5_shapes", "reference_counts_from_readme_not_verified"]}))
    lines.extend(["", "## Loader reconciliation", "", "| ID | Observed recordings | Reference (unverified) | Difference | Median N | NaN | Inf | Records with values < -1000 | Values < -1000 | Records with -5000 | Values == -5000 | Irregular time axes | Axis units |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"])
    for item in loader_summaries:
        if "loader_error" in item:
            lines.append(f"| {item['dataset_id']} | ERROR | | | | | | | | | | | {item['loader_error']} |")
        else:
            lines.append("| {dataset_id} | {recordings_observed} | {recordings_reference_readme_unverified} | {difference_observed_minus_reference} | {median_samples} | {nan_values} | {infinite_values} | {recordings_with_value_below_minus_1000} | {values_below_minus_1000} | {recordings_with_value_equal_minus_5000} | {values_equal_minus_5000} | {recordings_with_irregular_time_axis} | {axis_unit_recording_counts} |".format(**item))
    lines.extend([
        "",
        "## Reconciled Stage A differences",
        "",
        "- Calibration has 419 source paths (210 in `jiaozhdf`, 209 in `jiaozhun`) versus the module's 418. One filename uses `50-ppm` instead of `50ppm`; the raw files also contain byte-identical content under distinct filenames. Counts were not forced to the reference.",
        "- Exact `-5000` occurs in 8/419 calibration recordings, while the module narrative says 6. Four files have only one such sample; four have consecutive runs (314, 320, 537, and 1204 samples). These categories distinguish isolated dropout from long saturation without dropping data.",
        "- Fruit has 276 object IDs across the 40 CSV files. The previous loader omitted 30 series from three schema variants: Mango NIR uses `level`, Strawberry NIR and Carrot MQ4 omit a label column. The loader now preserves them, using `None` when no label exists.",
        "- Fruit session segmentation/resampling is not implemented here; irregular timestamps remain on their original seconds axis and are not assigned an `fs_hz`.",
    ])
    lines.extend(["", f"Inspected files: {len(records)}", f"Elapsed seconds: {time.perf_counter() - started:.2f}", "", "Detailed per-file parsing results: `file_inventory.json`.", "Loader-level counts/statistics: `loader_summary.json`."])
    (output / "audit_notes.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Datasets found: {sum(item.get('files_total', 0) > 0 for item in summaries)}/{len(DATASETS)}")
    print(f"Files inspected: {len(records)}; parse errors: {sum('error' in item for item in records)}")
    print(f"Wrote: {summary_path.relative_to(ROOT)}")
    print(f"Wrote: {(output / 'audit_notes.md').relative_to(ROOT)}")
    failed = any(item.get("status") == "MISSING" for item in summaries) or any("loader_error" in item for item in loader_summaries)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())