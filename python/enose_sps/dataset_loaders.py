"""Dataset-specific read-only loaders for the eight local SPS datasets."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Iterator

import h5py
import numpy as np
import pandas as pd

from .loaders import Recording


DATASET_FOLDERS = {
    "beef": "Dataset for electronic nose from various beef cuts",
    "pork": "The dataset for pork adulteration from electronic nose system",
    "explosives": "Mixed explosives dataset",
    "polymer": "Multi-Task Spiking Neural Network for Simultaneous Vapor Recognition and Concentration Estimation",
    "ob": "Staircase thermal modulation artificial OB dataset",
    "calibration": "Calibration chemicals selection for electronic noses based on Silhouette coefficient",
    "nh3h2": "NH3H2 Gas mixture dataset for Electronic Nose system",
    "fruit": "MOS-Based Gas and NIR Spectral Sensors Data for Quality Analysis of Fruits and Vegetables",
}


def _beef(folder: Path) -> Iterator[Recording]:
    workbook = next(folder.glob("*.xlsx"))
    with pd.ExcelFile(workbook) as book:
        for sheet in book.sheet_names:
            frame = pd.read_excel(book, sheet_name=sheet)
            channels = [name for name in frame.columns if str(name).startswith("MQ")]
            yield Recording(
                recording_id=sheet,
                axis=frame["Minute"].to_numpy(dtype=float),
                values=frame[channels].to_numpy(dtype=float),
                channel_names=[str(name) for name in channels],
                fs_hz=1 / 60,
                metadata={"dataset": "beef", "tvc": frame["TVC"].tolist(), "target_labels": frame["Label"].tolist(), "source_file": workbook.name},
                axis_unit="min",
                group_id=sheet,
            )


def _pork(folder: Path) -> Iterator[Recording]:
    data_folder = folder / "Data_Pork_Adulteration"
    channel_names = ["MQ2", "MQ4", "MQ6", "MQ9", "MQ135", "MQ136", "MQ137", "MQ138", "temperature", "humidity"]
    for path in sorted(data_folder.glob("*.csv")):
        frame = pd.read_csv(path, header=None)
        values = frame.apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float)
        if values.shape[1] != len(channel_names):
            raise ValueError(f"Expected 10 columns in {path}, found {values.shape[1]}")
        match = re.match(r"(S\d{3})_", path.stem)
        label = match.group(1) if match else None
        yield Recording(
            recording_id=path.stem,
            axis=np.arange(len(values), dtype=float) * 2,
            values=values,
            channel_names=channel_names,
            fs_hz=0.5,
            label=label,
            metadata={"dataset": "pork", "label_interpretation": "composition code retained; meat-percentage convention requires source-level cross-check", "source_file": path.name},
            axis_unit="s",
            group_id=label,
        )


def _explosives(folder: Path) -> Iterator[Recording]:
    data_folder = folder / "mixed_explosives_dataset"
    data_path = data_folder / "sensors_data_augmented.h5"
    labels = [line.strip() for line in (data_folder / "binary_labels_augmented.txt").read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    with h5py.File(data_path, "r") as handle:
        data = handle["dataset_1"]
        if len(data) != len(labels):
            raise ValueError(f"HDF5/label length mismatch: {len(data)} != {len(labels)}")
        channel_names = [f"MOX{index}" for index in range(1, data.shape[1])]
        for index, label in enumerate(labels):
            yield Recording(
                recording_id=f"explosives_{index:03d}",
                axis=np.arange(data.shape[2], dtype=float),
                values=np.asarray(data[index, 1:, :], dtype=float).T,
                channel_names=channel_names,
                fs_hz=1.0,
                label=label,
                metadata={"dataset": "explosives", "temperature_channel_discarded": True, "source_index": index},
                axis_unit="s",
                group_id=None,
            )


def _polymer(folder: Path) -> Iterator[Recording]:
    workbook = next(folder.glob("*.xlsx"))
    frame = pd.read_excel(workbook, sheet_name="Raw Data", header=None, skiprows=2)
    values = frame.apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float)
    if values.shape[1] != 56:
        raise ValueError(f"Expected 56 polymer channels, found {values.shape[1]}")
    channel_names = [f"IDA{ida}_Sensor{sensor}" for ida in range(1, 9) for sensor in range(1, 8)]
    yield Recording(
        recording_id="polymer_all_IDA",
        axis=np.arange(len(values), dtype=float) * 30,
        values=values,
        channel_names=channel_names,
        fs_hz=1 / 30,
        metadata={"dataset": "polymer", "IDA_count": 8, "sensors_per_IDA": 7, "source_file": workbook.name},
        axis_unit="s",
        group_id="single_workbook_recording",
    )


def _ob(folder: Path) -> Iterator[Recording]:
    data = pd.read_excel(folder / "data.xlsx", header=None).apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float)
    labels = pd.read_excel(folder / "label.xlsx", header=None).iloc[:, 0].to_numpy()
    if len(data) != len(labels) or data.shape[1] != 450:
        raise ValueError(f"Unexpected OB data/label shapes: {data.shape} and {labels.shape}")
    voltage = 2.6 + 0.2 * np.arange(15, dtype=float)
    for index, row in enumerate(data):
        yield Recording(
            recording_id=f"ob_{index:03d}",
            axis=voltage,
            values=row.reshape(30, 15).T,
            channel_names=[f"sensor_{sensor:02d}" for sensor in range(1, 31)],
            label=str(labels[index]),
            metadata={"dataset": "ob", "sample_index": index},
            axis_unit="V",
            group_id=str(labels[index]),
        )


def _calibration(folder: Path) -> Iterator[Recording]:
    data_folder = folder / "data" / "dataset"
    channel_names = [f"channel_{index:02d}" for index in range(1, 47)]
    for path in sorted(data_folder.rglob("*.txt")):
        if path.name.startswith("._"):
            continue
        frame = pd.read_csv(path, sep=r"\s+", header=None, dtype=str, encoding="utf-8")
        if frame.shape[1] != 56:
            raise ValueError(f"Expected 56 columns in {path}, found {frame.shape[1]}")
        values = frame.iloc[:, 5:51].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float)
        timestamps = pd.to_datetime(frame.iloc[:, 2] + " " + frame.iloc[:, 3], format="%Y/%m/%d %H:%M:%S", errors="coerce")
        if timestamps.isna().any():
            axis = np.arange(len(frame), dtype=float)
            fs_hz = None
            axis_unit = "sample"
        else:
            axis = timestamps.astype("int64").to_numpy(dtype=float) / 1e9
            axis -= axis[0]
            intervals = np.diff(axis)
            fs_hz = 1.0 if len(intervals) == 0 or np.allclose(intervals, 1.0, rtol=0, atol=1e-6) else None
            axis_unit = "s"
        yield Recording(
            recording_id=path.stem,
            axis=axis,
            values=values,
            channel_names=channel_names,
            fs_hz=fs_hz,
            label=None,
            metadata={"dataset": "calibration", "metadata_columns_uninterpreted": frame.iloc[0, [0, 1, 4, 51, 52, 53, 54, 55]].tolist(), "source_file": str(path)},
            axis_unit=axis_unit,
            group_id=path.parent.name,
        )


def _nh3h2(folder: Path) -> Iterator[Recording]:
    path = next(folder.glob("*.csv"))
    frame = pd.read_csv(path)
    signal_columns = [f"feature {index}" for index in range(1, 11)]
    targets = ["Gas A", "Gas B", "Label"]
    changes = frame[targets].ne(frame[targets].shift()).any(axis=1).to_numpy()
    starts = np.flatnonzero(changes).tolist()
    ends = starts[1:] + [len(frame)]
    for index, (start, end) in enumerate(zip(starts, ends)):
        group = frame.iloc[start:end]
        if group[targets].drop_duplicates().shape[0] != 1:
            raise ValueError(f"Mixture labels change inside inferred record {index}")
        gas_a, gas_b, label = group[targets].iloc[0].tolist()
        yield Recording(
            recording_id=f"nh3h2_{index:02d}",
            axis=np.arange(len(group), dtype=float),
            values=group[signal_columns].to_numpy(dtype=float),
            channel_names=signal_columns,
            label=str(label),
            metadata={"dataset": "nh3h2", "gas_a": float(gas_a), "gas_b": float(gas_b), "source_file": path.name},
            axis_unit="sample",
            group_id=f"{gas_a}_{gas_b}_{label}",
        )


def _fruit(folder: Path) -> Iterator[Recording]:
    data_folder = folder / "Dataset"
    for path in sorted(data_folder.rglob("*.csv")):
        frame = pd.read_csv(path)
        if not {"value", "feed_id", "created_at"}.issubset(frame.columns):
            continue
        label_column = "label" if "label" in frame.columns else "level" if "level" in frame.columns else None
        frame["created_at"] = pd.to_datetime(frame["created_at"], utc=True, errors="coerce")
        parsed: list[tuple[str, list[float]]] = []
        for value in frame["value"].astype(str):
            object_id, separator, raw_values = value.partition(":")
            if not separator:
                parsed.append((object_id, []))
                continue
            try:
                parsed.append((object_id, [float(item) for item in raw_values.split(",")]))
            except ValueError:
                parsed.append((object_id, []))
        frame["object_id"] = [item[0] for item in parsed]
        frame["parsed_values"] = [item[1] for item in parsed]
        commodity = path.parent.name
        sensor_name = path.stem
        for object_id, group in frame.groupby("object_id", sort=False):
            valid = group[group["parsed_values"].map(bool) & group["created_at"].notna()]
            if valid.empty or valid["parsed_values"].map(len).nunique() != 1:
                continue
            values = np.vstack(valid["parsed_values"].to_list())
            times = valid["created_at"].map(lambda timestamp: timestamp.timestamp()).to_numpy(dtype=float)
            axis = times - times[0]
            labels = valid[label_column].dropna().astype(str).unique() if label_column else []
            label = labels[0] if len(labels) == 1 else None
            label_sequence = valid[label_column].astype(str).tolist() if label_column else []
            steps = np.diff(axis)
            uniform = len(steps) < 2 or np.allclose(steps, steps[0], rtol=0, atol=1e-6)
            yield Recording(
                recording_id=f"{commodity}_{object_id}_{sensor_name}",
                axis=axis,
                values=values,
                channel_names=[sensor_name] if values.shape[1] == 1 else [f"{sensor_name}_{index:02d}" for index in range(1, values.shape[1] + 1)],
                label=label,
                metadata={
                    "dataset": "fruit",
                    "commodity": commodity,
                    "object_id": str(object_id),
                    "feed_id": int(valid["feed_id"].iloc[0]),
                    "feed_ids": sorted(int(value) for value in valid["feed_id"].dropna().unique()),
                    "feed_id_sequence": [
                        int(value) if pd.notna(value) else None for value in valid["feed_id"]
                    ],
                    "source_file": str(path.relative_to(folder)),
                    "label_column": label_column,
                    "time_axis": "UTC seconds relative to first sample",
                    "created_at_utc_s": times.tolist(),
                    "uniform_sampling": bool(uniform),
                    "label_sequence": label_sequence,
                },
                axis_unit="s",
                group_id=f"{commodity}_{object_id}",
            )


def iter_recordings(root: str | Path, dataset_id: str) -> Iterator[Recording]:
    """Yield source recordings without combining target data into signal channels."""
    root = Path(root)
    if dataset_id not in DATASET_FOLDERS:
        raise ValueError(f"Unknown dataset_id: {dataset_id}")
    folder = root / "Datasets" / DATASET_FOLDERS[dataset_id]
    if not folder.is_dir():
        raise FileNotFoundError(folder)
    loaders = {
        "beef": _beef,
        "pork": _pork,
        "explosives": _explosives,
        "polymer": _polymer,
        "ob": _ob,
        "calibration": _calibration,
        "nh3h2": _nh3h2,
        "fruit": _fruit,
    }
    yield from loaders[dataset_id](folder)
