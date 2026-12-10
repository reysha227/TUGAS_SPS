from __future__ import annotations

import csv
from itertools import islice
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from enose_sps import iter_recordings
from enose_sps.dataset_loaders import DATASET_FOLDERS


def _axis_name(unit: str) -> str:
    return {"s": "time_s", "min": "time_min", "V": "voltage_V"}.get(unit, "sample")


def _write_example(recording, dataset_id: str, destination: Path) -> None:
    metadata = [f"dataset={dataset_id}", f"name={recording.recording_id}"]
    if recording.label is not None:
        metadata.append(f"label={recording.label}")
    if recording.fs_hz is not None:
        metadata.append(f"fs={recording.fs_hz:.10g}")
    metadata.extend([f"axis_unit={recording.axis_unit}", f"channels={recording.values.shape[1]}"])
    with destination.open("w", newline="", encoding="utf-8") as handle:
        handle.write("# " + "; ".join(metadata) + "\n")
        writer = csv.writer(handle)
        writer.writerow([_axis_name(recording.axis_unit), *recording.channel_names])
        for axis_value, row in zip(recording.axis, recording.values):
            writer.writerow([axis_value, *row])


def _write_figure(recording, dataset_id: str, destination: Path) -> None:
    channels = min(recording.values.shape[1], 6)
    figure, axis = plt.subplots(figsize=(10, 5), constrained_layout=True)
    for index in range(channels):
        axis.plot(recording.axis, recording.values[:, index], linewidth=0.8, label=recording.channel_names[index])
    axis.set_title(f"{dataset_id}: {recording.recording_id}")
    axis.set_xlabel(f"Axis ({recording.axis_unit})")
    axis.set_ylabel("Raw sensor value")
    axis.grid(alpha=0.25)
    axis.legend(loc="best", fontsize="small", ncols=2)
    figure.savefig(destination, dpi=140)
    plt.close(figure)


def main() -> int:
    started = time.perf_counter()
    sample_dir = ROOT / "sample_data"
    figure_dir = ROOT / "outputs" / "audit" / "initial_figures"
    sample_dir.mkdir(parents=True, exist_ok=True)
    figure_dir.mkdir(parents=True, exist_ok=True)
    failures: list[str] = []

    for dataset_id in DATASET_FOLDERS:
        try:
            recording = next(iter_recordings(ROOT, dataset_id), None)
            if recording is None:
                raise ValueError("loader yielded no recordings")
            _write_example(recording, dataset_id, sample_dir / f"{dataset_id}.csv")
            _write_figure(recording, dataset_id, figure_dir / f"{dataset_id}.png")
            print(f"PASS {dataset_id}: {recording.values.shape[0]} x {recording.values.shape[1]}, axis={recording.axis_unit}, fs={recording.fs_hz}")
        except Exception as error:
            failures.append(f"{dataset_id}: {type(error).__name__}: {error}")
            print(f"FAIL {failures[-1]}")

    print(f"Elapsed seconds: {time.perf_counter() - started:.2f}")
    print(f"Examples: {sample_dir.relative_to(ROOT)}")
    print(f"Figures: {figure_dir.relative_to(ROOT)}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
