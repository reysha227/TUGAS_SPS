"""Reproducible, dataset-specific SPS analyses for projects P1-P8."""

from __future__ import annotations

import json
import re
import time
from itertools import islice
from pathlib import Path
from typing import Any, Callable

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import ndimage
from scipy.signal import find_peaks
from sklearn.base import clone
from sklearn.decomposition import PCA
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    silhouette_samples,
)
from sklearn.model_selection import LeaveOneGroupOut, StratifiedKFold
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge

from . import dsp
from .dataset_loaders import iter_recordings
from .loaders import Recording


ROOT = Path(__file__).resolve().parents[2]
PROJECTS = {
    "P1": ("beef", "P1_beef"),
    "P2": ("pork", "P2_pork"),
    "P3": ("explosives", "P3_explosives"),
    "P4": ("polymer", "P4_polymer"),
    "P5": ("ob", "P5_ob"),
    "P6": ("calibration", "P6_calibration"),
    "P7": ("nh3h2", "P7_nh3h2"),
    "P8": ("fruit", "P8_fruit"),
}
SEED = 42
SOURCE_COUNTS: dict[str, int] = {}


def _jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if pd.isna(value):
        return None
    return value


def _save_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(_jsonable(payload), indent=2, ensure_ascii=False), encoding="utf-8")


def _features(values: np.ndarray, *, n_fft_bins: int = 12) -> np.ndarray:
    """Fixed-size per-channel temporal and spectral descriptors for uniform records."""
    data = np.asarray(values, dtype=float)
    if data.ndim == 1:
        data = data[:, None]
    if data.ndim != 2 or not len(data):
        raise ValueError("features require a non-empty N x C matrix")
    data = np.nan_to_num(data, nan=0.0, posinf=0.0, neginf=0.0)
    outputs: list[float] = []
    coordinates = np.linspace(-1.0, 1.0, len(data))
    for channel in data.T:
        centered = channel - np.mean(channel)
        spectrum = np.abs(np.fft.rfft(centered * np.hanning(len(centered))))
        scale = np.linalg.norm(spectrum) + 1e-12
        bins = np.zeros(n_fft_bins, dtype=float)
        usable = min(n_fft_bins, max(0, len(spectrum) - 1))
        if usable:
            bins[:usable] = spectrum[1:usable + 1] / scale
        outputs.extend(
            [
                float(np.mean(channel)),
                float(np.std(channel)),
                float(np.min(channel)),
                float(np.max(channel)),
                float(np.median(channel)),
                float(np.quantile(channel, 0.9) - np.quantile(channel, 0.1)),
                float(np.dot(centered, coordinates) / max(len(channel), 1)),
                float(np.trapezoid(channel) / max(len(channel) - 1, 1)),
                float(np.sqrt(np.mean(channel**2))),
                float(np.sum(centered**2)),
            ]
        )
        outputs.extend(bins.tolist())
    return np.asarray(outputs, dtype=float)


def _class_metrics(y: np.ndarray, pred: np.ndarray, labels: Any | None = None) -> dict[str, float]:
    label_set = sorted(set(labels if labels is not None else set(np.asarray(y).tolist()) | set(np.asarray(pred).tolist())))
    if not label_set:
        raise ValueError("classification metrics require at least one class label")
    matrix = confusion_matrix(y, pred, labels=label_set)
    class_support = matrix.sum(axis=1)
    per_class_recall = np.divide(
        matrix.diagonal(),
        class_support,
        out=np.zeros_like(class_support, dtype=float),
        where=class_support > 0,
    )
    balanced = float(np.mean(per_class_recall[class_support > 0])) if np.any(class_support > 0) else 0.0
    return {
        "accuracy": float(accuracy_score(y, pred)),
        "balanced_accuracy": balanced,
        "macro_f1": float(f1_score(y, pred, labels=label_set, average="macro", zero_division=0)),
    }


def _cv_classify(
    x: np.ndarray,
    y: np.ndarray,
    *,
    estimator: Any,
    splitter: Any,
    groups: np.ndarray | None = None,
) -> tuple[dict[str, Any], np.ndarray]:
    predictions = np.empty(len(y), dtype=object)
    folds: list[dict[str, Any]] = []
    labels = sorted(np.unique(y))
    split_iter = splitter.split(x, y, groups) if groups is not None else splitter.split(x, y)
    for train, test in split_iter:
        model = make_pipeline(StandardScaler(), clone(estimator))
        model.fit(x[train], y[train])
        predictions[test] = model.predict(x[test])
        folds.append({"n_train": int(len(train)), "n_test": int(len(test)), **_class_metrics(y[test], predictions[test], labels)})
    result = {
        **_class_metrics(y, predictions, labels),
        "fold_mean_accuracy": float(np.mean([fold["accuracy"] for fold in folds])),
        "fold_std_accuracy": float(np.std([fold["accuracy"] for fold in folds], ddof=1)) if len(folds) > 1 else 0.0,
        "folds": folds,
    }
    return result, predictions


def _group_cv_classify(
    x: np.ndarray, y: np.ndarray, groups: np.ndarray, estimator: Any
) -> tuple[dict[str, Any], np.ndarray, pd.DataFrame]:
    logo = LeaveOneGroupOut()
    predictions = np.empty(len(y), dtype=object)
    rows = []
    labels = sorted(np.unique(y))
    for train, test in logo.split(x, y, groups):
        model = make_pipeline(StandardScaler(), clone(estimator))
        model.fit(x[train], y[train])
        predictions[test] = model.predict(x[test])
        group_name = str(groups[test[0]])
        rows.append({"held_out_group": group_name, "n_test": len(test), **_class_metrics(y[test], predictions[test], labels)})
    values = _class_metrics(y, predictions, labels)
    values["group_mean_accuracy"] = float(np.mean([row["accuracy"] for row in rows]))
    values["group_std_accuracy"] = float(np.std([row["accuracy"] for row in rows], ddof=1)) if len(rows) > 1 else 0.0
    return values, predictions, pd.DataFrame(rows)


def _plot_recording(record: Recording, out: Path, title: str, *, channel: int = 0, filters: dict[str, np.ndarray] | None = None) -> None:
    raw = record.values[:, channel]
    fig, axes = plt.subplots(2, 1, figsize=(10, 7), constrained_layout=True)
    axes[0].plot(record.axis, raw, label="raw", linewidth=1.0, alpha=0.75)
    for name, filtered in (filters or {}).items():
        axes[0].plot(record.axis, filtered, label=name, linewidth=1.0)
    axes[0].set_title(f"{title}: {record.channel_names[channel]}")
    axes[0].set_xlabel(f"Axis ({record.axis_unit})")
    axes[0].set_ylabel("Sensor response")
    axes[0].legend()
    uniform_axis = len(record.axis) >= 3 and bool(np.allclose(np.diff(record.axis), np.diff(record.axis)[0], rtol=1e-5, atol=1e-10))
    if record.fs_hz is not None and len(raw) >= 8 and uniform_axis:
        f, p = dsp.welch(raw, fs=record.fs_hz, nperseg=min(256, len(raw)))
        axes[1].plot(f, 10 * np.log10(np.maximum(p, 1e-20)), label="raw")
        for name, filtered in (filters or {}).items():
            ff, pp = dsp.welch(filtered, fs=record.fs_hz, nperseg=min(256, len(filtered)))
            axes[1].plot(ff, 10 * np.log10(np.maximum(pp, 1e-20)), label=name)
        frequency_unit = "Hz" if record.axis_unit in {"s", "min"} else f"cycles/{record.axis_unit}"
        axes[1].set_xlabel(f"Frequency ({frequency_unit})")
        axes[1].set_ylabel("PSD (dB / unit)")
        axes[1].set_title("Welch power spectrum")
        axes[1].legend()
    elif not uniform_axis:
        intervals = np.diff(record.axis)
        if len(intervals):
            axes[1].hist(intervals, bins=min(40, max(5, int(np.sqrt(len(intervals))))), color="#4477aa")
            axes[1].set_xlabel(f"Adjacent-sample gap ({record.axis_unit})")
            axes[1].set_ylabel("Count")
            axes[1].set_title("Irregular-axis gap distribution; no FFT applied")
        else:
            axes[1].text(0.5, 0.5, "Insufficient timestamps for gap or frequency analysis", ha="center", va="center")
            axes[1].set_axis_off()
    else:
        spectrum = np.abs(np.fft.rfft(raw - np.mean(raw)))
        axes[1].plot(np.arange(len(spectrum)), spectrum)
        axes[1].set_xlabel("DFT bin (no physical sampling rate claimed)")
        axes[1].set_ylabel("Magnitude")
        axes[1].set_title("DFT magnitude")
    fig.savefig(out, dpi=140)
    plt.close(fig)


def _lfilter_signal(b: np.ndarray, a: np.ndarray, signal: np.ndarray) -> np.ndarray:
    output = dsp.lfilter(b, a, signal)
    if not isinstance(output, np.ndarray):
        raise RuntimeError("lfilter returned state despite return_state being disabled")
    return output


def _plot_confusion(y: np.ndarray, pred: np.ndarray, labels: list[str], path: Path, title: str) -> None:
    matrix = confusion_matrix(y, pred, labels=labels)
    fig, ax = plt.subplots(figsize=(max(6, len(labels) * 0.55), max(5, len(labels) * 0.48)), constrained_layout=True)
    image = ax.imshow(matrix, cmap="Blues")
    ax.set_xticks(np.arange(len(labels)), labels, rotation=45, ha="right")
    ax.set_yticks(np.arange(len(labels)), labels)
    ax.set_xlabel("Predicted")
    ax.set_ylabel("Observed")
    ax.set_title(title)
    for row in range(matrix.shape[0]):
        for column in range(matrix.shape[1]):
            ax.text(column, row, str(matrix[row, column]), ha="center", va="center", fontsize=8)
    fig.colorbar(image, ax=ax)
    fig.savefig(path, dpi=140)
    plt.close(fig)


def _write_analysis(out: Path, title: str, method: str, results: dict[str, Any], limitations: list[str] | None = None) -> None:
    lines = [
        f"# {title}",
        "",
        "## Methods",
        method,
        "",
        "## Measured results",
        "",
        "```json",
        json.dumps(_jsonable(results), indent=2, ensure_ascii=False),
        "```",
        "",
        "## Limitations",
    ]
    lines.extend(f"- {item}" for item in (limitations or ["No additional dataset-specific limitation identified beyond the scope described above."]))
    lines.extend(["", "## Reproduction", "`python scripts/run_all.py --project " + out.name[:2] + "`", ""])
    (out / "analysis.md").write_text("\n".join(lines), encoding="utf-8")


def _project_dir(project_id: str) -> Path:
    return ROOT / "outputs" / PROJECTS[project_id][1]


def _records(project_id: str, smoke: bool) -> list[Recording]:
    dataset_id = PROJECTS[project_id][0]
    if smoke and project_id == "P6":
        summary_path = ROOT / "outputs" / "audit" / "loader_summary.json"
        if summary_path.is_file():
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
            SOURCE_COUNTS[project_id] = next(
                int(item["recordings_observed"]) for item in summary if item["dataset_id"] == dataset_id
            )
        return list(islice(iter_recordings(ROOT, dataset_id), 12))
    records = list(iter_recordings(ROOT, dataset_id))
    SOURCE_COUNTS[project_id] = len(records)
    if smoke and project_id == "P2":
        chosen = []
        for label in sorted({record.label for record in records if record.label is not None}):
            chosen.extend([record for record in records if record.label == label][:8])
        return chosen
    if smoke and project_id == "P3":
        chosen = []
        for label in sorted({record.label for record in records if record.label is not None}):
            chosen.extend([record for record in records if record.label == label][:10])
        return chosen
    if smoke and project_id == "P6":
        return records[:12]
    if smoke and project_id in {"P5", "P8"}:
        return records
    if smoke:
        return records[: max(12, min(len(records), 80))]
    return records


def _run_p1(records: list[Recording], out: Path) -> dict[str, Any]:
    all_x: dict[str, list[np.ndarray]] = {name: [] for name in ("raw", "MA15", "MA61", "SG11")}
    all_y: list[np.ndarray] = []
    all_tvc: list[np.ndarray] = []
    all_group: list[str] = []
    transition_rows: list[dict[str, Any]] = []
    for record in records:
        target = np.asarray(record.metadata["target_labels"], dtype=int)
        tvc = np.asarray(record.metadata["tvc"], dtype=float)
        if len(np.unique(tvc)) < 2:
            transition_rows.append({"cut": record.recording_id, "status": "TVC target is constant in source sheet"})
        for name in all_x:
            if name == "raw":
                filtered = record.values
            elif name == "MA15":
                filtered = np.column_stack([dsp.moving_average(record.values[:, c], 15, boundary="reflect") for c in range(record.values.shape[1])])
            elif name == "MA61":
                filtered = np.column_stack([dsp.moving_average(record.values[:, c], 61, boundary="reflect") for c in range(record.values.shape[1])])
            else:
                filtered = np.column_stack([dsp.savitzky_golay(record.values[:, c], 11, 2) for c in range(record.values.shape[1])])
            indices = np.arange(0, len(target), 10)
            all_x[name].append(filtered[indices])
        indices = np.arange(0, len(target), 10)
        all_y.append(target[indices])
        all_tvc.append(tvc[indices])
        all_group.extend([record.recording_id] * len(indices))
        changes = np.flatnonzero(np.diff(target) != 0) + 1
        transition_rows.extend(
            {"cut": record.recording_id, "sample_minute": int(i), "from_label": int(target[i - 1]), "to_label": int(target[i]), "tvc_at_transition": float(tvc[i])}
            for i in changes
        )
    y = np.concatenate(all_y).astype(str)
    groups = np.asarray(all_group)
    tvc_target = np.concatenate(all_tvc)
    results: dict[str, Any] = {"recordings": len(records), "sample_stride_minutes": 10, "filters": {}}
    predictions: dict[str, np.ndarray] = {}
    group_tables = []
    regression: dict[str, Any] = {}
    regression_rows = []
    for name, matrices in all_x.items():
        x = np.concatenate(matrices)
        summary, pred, table = _group_cv_classify(x, y, groups, LinearDiscriminantAnalysis(solver="lsqr", shrinkage="auto"))
        results["filters"][name] = summary
        predictions[name] = pred
        table.insert(0, "filter", name)
        group_tables.append(table)
        regression_predictions = np.empty_like(tvc_target)
        regression_folds = []
        for train, test in LeaveOneGroupOut().split(x, tvc_target, groups):
            model = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
            model.fit(x[train], tvc_target[train])
            regression_predictions[test] = model.predict(x[test])
            regression_folds.append({
                "held_out_cut": str(groups[test[0]]),
                "MAE": float(mean_absolute_error(tvc_target[test], regression_predictions[test])),
                "RMSE": float(np.sqrt(mean_squared_error(tvc_target[test], regression_predictions[test]))),
            })
        regression[name] = {
            "R2": float(r2_score(tvc_target, regression_predictions)),
            "MAE": float(mean_absolute_error(tvc_target, regression_predictions)),
            "RMSE": float(np.sqrt(mean_squared_error(tvc_target, regression_predictions))),
            "group_mean_MAE": float(np.mean([fold["MAE"] for fold in regression_folds])),
            "group_std_MAE": float(np.std([fold["MAE"] for fold in regression_folds], ddof=1)),
        }
        regression_rows.extend(
            {"filter": name, "recording_id": groups[i], "actual_TVC": tvc_target[i], "predicted_TVC": regression_predictions[i]}
            for i in range(len(tvc_target))
        )
    pd.concat(group_tables, ignore_index=True).to_csv(out / "leave_one_cut_out.csv", index=False)
    pd.DataFrame(regression_rows).to_csv(out / "tvc_loo_predictions.csv", index=False)
    results["TVC_regression"] = regression
    pd.DataFrame(transition_rows).to_csv(out / "quality_transitions.csv", index=False)
    labels = sorted(np.unique(y))
    _plot_confusion(y, predictions["MA15"], labels, out / "confusion_matrix.png", "Beef quality class; leave-one-cut-out")
    transition_detection = []
    cursor = 0
    for record in records:
        target = np.asarray(record.metadata["target_labels"], dtype=int)
        indices = np.arange(0, len(target), 10)
        predicted = predictions["MA15"][cursor:cursor + len(indices)].astype(int)
        cursor += len(indices)
        for boundary in np.flatnonzero(np.diff(target) != 0) + 1:
            eligible = np.flatnonzero(indices >= boundary)
            matched = next((position for position in eligible if predicted[position] == target[indices[position]]), None)
            transition_detection.append({
                "cut": record.recording_id,
                "transition_sample_minute": int(boundary),
                "from_label": int(target[boundary - 1]),
                "to_label": int(target[boundary]),
                "detection_delay_minutes": int(indices[matched] - boundary) if matched is not None else None,
                "detected": matched is not None,
                "sampling_stride_minutes": 10,
            })
    pd.DataFrame(transition_detection).to_csv(out / "transition_detection.csv", index=False)
    results["transition_detection"] = {
        "definition": "First 10-minute sampled MA15-LDA prediction matching the new source label at or after its first observed sample.",
        "n_transitions": len(transition_detection),
        "detected": int(sum(row["detected"] for row in transition_detection)),
        "mean_delay_minutes": float(np.mean([row["detection_delay_minutes"] for row in transition_detection if row["detected"]])) if any(row["detected"] for row in transition_detection) else None,
    }
    sample = records[0]
    filters = {
        "MA15": dsp.moving_average(sample.values[:, 0], 15, boundary="reflect"),
        "MA61": dsp.moving_average(sample.values[:, 0], 61, boundary="reflect"),
        "SG11": dsp.savitzky_golay(sample.values[:, 0], 11, 2),
    }
    channel = sample.channel_names.index("MQ135") if "MQ135" in sample.channel_names else 0
    _plot_recording(sample, out / "filter_and_spectrum.png", "Beef spoilage signal", channel=channel, filters=filters)
    return results


def _run_p2(records: list[Recording], out: Path) -> dict[str, Any]:
    y = np.asarray([r.label for r in records], dtype=str)
    raw = np.vstack([_features(r.values) for r in records])
    variants: dict[str, np.ndarray] = {"raw": raw}
    for name, filter_fn in [
        ("MA11", lambda x: np.column_stack([dsp.moving_average(x[:, c], 11, boundary="reflect") for c in range(x.shape[1])])),
        ("SG11_2", lambda x: np.column_stack([dsp.savitzky_golay(x[:, c], 11, 2) for c in range(x.shape[1])])),
    ]:
        variants[name] = np.vstack([_features(filter_fn(r.values)) for r in records])
    folds = StratifiedKFold(n_splits=5 if min(np.unique(y, return_counts=True)[1]) >= 5 else 2, shuffle=True, random_state=SEED)
    results: dict[str, Any] = {"recordings": len(records), "class_counts": pd.Series(y).value_counts().to_dict(), "seed": SEED, "features": {}}
    main_pred = None
    for name, x in variants.items():
        for model_name, estimator in [
            ("LDA", LinearDiscriminantAnalysis(solver="lsqr", shrinkage="auto")),
            ("kNN_k5", KNeighborsClassifier(n_neighbors=5)),
        ]:
            summary, pred = _cv_classify(x, y, estimator=estimator, splitter=folds)
            results["features"].setdefault(name, {})[model_name] = summary
            if name == "MA11" and model_name == "LDA":
                main_pred = pred
    labels = sorted(np.unique(y))
    if main_pred is not None:
        _plot_confusion(y, main_pred, labels, out / "confusion_matrix.png", "Pork composition: stratified 5-fold LDA")
    pd.DataFrame({"recording_id": [r.recording_id for r in records], "label": y}).to_csv(out / "sample_manifest.csv", index=False)
    sample = records[0]
    _plot_recording(sample, out / "filter_and_spectrum.png", "Pork response", channel=4, filters={
        "MA11": dsp.moving_average(sample.values[:, 4], 11, boundary="reflect"),
        "SG11,2": dsp.savitzky_golay(sample.values[:, 4], 11, 2),
    })
    # Paired dither is applied only to held-out observations; no noisy twin enters training.
    rng = np.random.default_rng(SEED)
    noisy_signals = []
    for record in records:
        noise = rng.normal(0.0, 0.01 * np.std(record.values, axis=0, ddof=1), size=record.values.shape)
        perturbed = record.values + noise
        filtered = np.column_stack([dsp.moving_average(perturbed[:, c], 11, boundary="reflect") for c in range(perturbed.shape[1])])
        noisy_signals.append(_features(filtered))
    noisy = np.vstack(noisy_signals)
    paired = []
    for train, test in folds.split(raw, y):
        model = make_pipeline(StandardScaler(), LinearDiscriminantAnalysis(solver="lsqr", shrinkage="auto"))
        model.fit(variants["MA11"][train], y[train])
        noisy_predictions = np.asarray(model.predict(noisy[test]), dtype=object)
        paired.extend(zip(test.tolist(), noisy_predictions.tolist()))
    noisy_pred = np.empty(len(y), dtype=object)
    for index, value in paired:
        noisy_pred[index] = value
    results["dither_test"] = {
        "seed": SEED,
        "noise_std": "0.01 times each sensor channel's within-record standard deviation; paired dithered test copies are absent from training",
        **_class_metrics(y, noisy_pred),
    }
    # Show that 1024-point padding interpolates the spectrum rather than adding observations.
    signal0 = records[0].values[:, 4] - np.mean(records[0].values[:, 4])
    spectral_rows = []
    for win_name in ("rect", "hann"):
        window = dsp.window(win_name, len(signal0))
        for nfft in (64, 1024):
            spectrum = np.abs(np.fft.rfft(signal0 * window, n=nfft))
            spectral_rows.extend({"window": win_name, "nfft": nfft, "bin": i, "magnitude": float(v)} for i, v in enumerate(spectrum))
    pd.DataFrame(spectral_rows).to_csv(out / "dft_window_padding.csv", index=False)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), constrained_layout=True)
    for axis, win_name in zip(axes, ("rect", "hann")):
        window = dsp.window(win_name, len(signal0))
        for nfft in (64, 1024):
            spectrum = np.abs(np.fft.rfft(signal0 * window, n=nfft))
            axis.plot(np.linspace(0, 0.5, len(spectrum)), spectrum, label=f"n={nfft}")
        axis.set(title=f"{win_name} window", xlabel="Normalized frequency (cycles/sample)", ylabel="Magnitude")
        axis.legend()
    fig.suptitle("Zero-padding interpolates the DFT grid; it does not add observations")
    fig.savefig(out / "dft_window_padding.png", dpi=140)
    plt.close(fig)
    return results


def _run_p3(records: list[Recording], out: Path) -> dict[str, Any]:
    y = np.asarray([r.label for r in records], dtype=str)
    minimum = min(np.unique(y, return_counts=True)[1])
    folds = StratifiedKFold(n_splits=5 if minimum >= 5 else 2, shuffle=True, random_state=SEED)
    tau_seconds = 6.0
    results: dict[str, Any] = {
        "recordings": len(records),
        "class_counts": pd.Series(y).value_counts().to_dict(),
        "prefix_seconds": {},
        "dynamic_compensation": {
            "formula": "c_hat[n] = y[n] + tau * dy[n]/dt",
            "tau_seconds": tau_seconds,
            "tau_source": "fixed example parameter tau=6 s shown for the first-order sensor model in the course module; not estimated from held-out labels",
            "derivative": "central difference computed using only the evaluated prefix",
        },
        "augmentation_lineage": "source-ID lineage for augmented rows is not available in the local HDF5/labels",
    }
    predictions_main = None
    for duration in (30, 60, 120, 300):
        n = min(duration, records[0].values.shape[0])
        variants: dict[str, np.ndarray] = {}
        for method in ("raw", "SG11_2", "Butterworth4_causal", "Dynamic_comp_tau6s"):
            feats = []
            for record in records:
                prefix = record.values[:n]
                if method == "SG11_2":
                    prefix = np.column_stack([dsp.savitzky_golay(prefix[:, c], min(11, n if n % 2 else n - 1), 2) for c in range(prefix.shape[1])])
                elif method == "Butterworth4_causal":
                    b, a = dsp.butterworth(4, 0.03, fs=1.0)
                    prefix = np.column_stack([_lfilter_signal(b, a, prefix[:, c]) for c in range(prefix.shape[1])])
                elif method == "Dynamic_comp_tau6s":
                    prefix = np.column_stack([
                        dsp.compensate_dynamic(prefix[:, c], tau=tau_seconds, fs=1.0)
                        for c in range(prefix.shape[1])
                    ])
                feats.append(_features(prefix, n_fft_bins=10))
            variants[method] = np.vstack(feats)
        results["prefix_seconds"][str(duration)] = {}
        for method, x in variants.items():
            summary, pred = _cv_classify(x, y, estimator=LinearDiscriminantAnalysis(solver="lsqr", shrinkage="auto"), splitter=folds)
            results["prefix_seconds"][str(duration)][method] = summary
            if duration == 300 and method == "SG11_2":
                predictions_main = pred
    if predictions_main is not None:
        _plot_confusion(y, predictions_main, sorted(np.unique(y)), out / "confusion_matrix.png", "Explosives labels; 300-second prefix")
    sample = records[0]
    b, a = dsp.butterworth(4, 0.03, fs=1.0)
    _plot_recording(sample, out / "filter_and_spectrum.png", "MOX signal", channel=0, filters={
        "SG11,2": dsp.savitzky_golay(sample.values[:, 0], 11, 2),
        "Butterworth 4, causal": _lfilter_signal(b, a, sample.values[:, 0]),
        "Butterworth 4, offline zero-phase": dsp.filtfilt(b, a, sample.values[:, 0]),
        "Dynamic compensation tau=6 s": dsp.compensate_dynamic(sample.values[:, 0], tau=tau_seconds, fs=1.0),
    })
    return results


def _run_p4(records: list[Recording], out: Path) -> tuple[dict[str, Any], list[str]]:
    record = records[0]
    cycle_length = 80
    usable = (len(record.values) // cycle_length) * cycle_length
    cycles = record.values[:usable].reshape(-1, cycle_length, record.values.shape[1])
    rows = []
    onset_counts = []
    derivative_counts: dict[str, int] = {}
    for cycle_index, cycle in enumerate(cycles):
        for channel, name in enumerate(record.channel_names):
            signal_values = cycle[:, channel]
            smoothed = dsp.savitzky_golay(signal_values, 9, 2)
            derivative = dsp.savitzky_golay(signal_values, 9, 2, deriv=1, delta=30.0)
            median = np.median(derivative)
            mad = np.median(np.abs(derivative - median))
            threshold = median + 4.0 * max(1.4826 * mad, np.finfo(float).eps)
            detected = np.flatnonzero(derivative > threshold)
            onset_counts.append({"cycle": cycle_index, "channel": name, "onset_count": int(len(detected)), "threshold": float(threshold)})
            derivative_counts[name] = derivative_counts.get(name, 0) + int(len(detected))
            rows.append({"cycle": cycle_index, "channel": name, "mean": float(np.mean(smoothed)), "std": float(np.std(smoothed)), "slope_per_s": float(np.polyfit(np.arange(cycle_length) * 30, smoothed, 1)[0]), "onset_count": int(len(detected))})
    pd.DataFrame(rows).to_csv(out / "cycle_features.csv", index=False)
    pd.DataFrame(onset_counts).to_csv(out / "onset_detections.csv", index=False)
    template_threshold = 0.8
    template_counts: dict[str, int] = {}
    template_rows = []
    window = np.ones(cycle_length)
    for channel, name in enumerate(record.channel_names):
        signal_values = dsp.savitzky_golay(record.values[:, channel], 9, 2)
        template = dsp.savitzky_golay(cycles[0, :, channel], 9, 2)
        template = template - np.mean(template)
        template_energy = float(np.dot(template, template))
        if template_energy <= np.finfo(float).eps:
            peaks = np.asarray([], dtype=int)
        else:
            correlation = dsp.convolve(signal_values, template[::-1], "valid")
            rolling_sum = np.convolve(signal_values, window, mode="valid")
            rolling_energy = np.convolve(signal_values**2, window, mode="valid") - rolling_sum**2 / cycle_length
            denominator = np.sqrt(template_energy * np.maximum(rolling_energy, 0.0))
            normalized = np.divide(
                correlation,
                denominator,
                out=np.zeros_like(correlation),
                where=denominator > np.finfo(float).eps,
            )
            peaks, _ = find_peaks(np.clip(normalized, -1.0, 1.0), height=template_threshold, distance=cycle_length // 2)
        template_counts[name] = int(len(peaks))
        template_rows.append({
            "channel": name,
            "template_cycle": 0,
            "normalized_correlation_threshold": template_threshold,
            "minimum_peak_distance_samples": cycle_length // 2,
            "template_match_count": int(len(peaks)),
            "peak_start_samples": "|".join(map(str, peaks.tolist())),
        })
    pd.DataFrame(template_rows).to_csv(out / "template_correlation.csv", index=False)
    pd.DataFrame([
        {
            "channel": name,
            "SG_derivative_threshold_count": derivative_counts.get(name, 0),
            "first_cycle_template_match_count": template_counts.get(name, 0),
            "ground_truth_available": False,
        }
        for name in record.channel_names
    ]).to_csv(out / "onset_method_comparison.csv", index=False)
    channel = 0
    t = np.arange(cycle_length) * 30.0
    first_cycle = cycles[0, :, channel]
    fig, ax = plt.subplots(figsize=(9, 4), constrained_layout=True)
    ax.plot(t, first_cycle, label="raw")
    ax.plot(t, dsp.savitzky_golay(first_cycle, 9, 2), label="SG(9,2)")
    ax.set(xlabel="Time (s)", ylabel="Resistance", title=f"Polymer first 80-sample cycle: {record.channel_names[channel]}")
    ax.legend()
    fig.savefig(out / "filter_and_spectrum.png", dpi=140)
    plt.close(fig)
    f, p = dsp.welch(first_cycle, fs=1 / 30, nperseg=64, noverlap=56, window_name="hann")
    pd.DataFrame({"frequency_hz": f, "psd": p}).to_csv(out / "cycle_welch.csv", index=False)
    stft_f, stft_t, stft_values = dsp.stft(record.values[:, channel], fs=1 / 30, nperseg=128, noverlap=112, window_name="hann")
    pd.DataFrame(np.abs(stft_values), index=stft_f, columns=stft_t).to_csv(out / "stft_magnitude.csv", index_label="frequency_hz")
    fig, ax = plt.subplots(figsize=(9, 4), constrained_layout=True)
    image = ax.pcolormesh(stft_t, stft_f, 20 * np.log10(np.maximum(np.abs(stft_values), 1e-12)), shading="auto", cmap="magma")
    ax.set(xlabel="Time (s)", ylabel="Frequency (Hz)", title=f"STFT Hann(128), overlap 112: {record.channel_names[channel]}")
    fig.colorbar(image, ax=ax, label="Magnitude (dB)")
    fig.savefig(out / "stft.png", dpi=140)
    plt.close(fig)
    results = {
        "recording_samples": len(record.values),
        "channels": record.values.shape[1],
        "cycle_length_samples": cycle_length,
        "complete_cycles": int(len(cycles)),
        "trailing_samples_excluded_from_cycle_analysis": int(len(record.values) - usable),
        "cycle_interval_s": 30,
        "stft": "Hann 128 samples with 112 overlap applied to the full 3800-sample recording, not to individual 80-sample cycles.",
        "classification_regression": "not run: only one workbook recording and no vapor/concentration annotations in its only worksheet",
        "mean_onsets_per_channel_cycle": float(np.mean([row["onset_count"] for row in onset_counts])) if onset_counts else 0.0,
        "template_correlation": {
            "template": "SG(9,2)-smoothed first complete 80-sample cycle, per channel",
            "normalized_correlation_threshold": template_threshold,
            "minimum_peak_distance_samples": cycle_length // 2,
            "mean_matches_per_channel": float(np.mean(list(template_counts.values()))) if template_counts else 0.0,
            "comparison": "algorithmic event counts only; no ground-truth onset annotations are available",
        },
    }
    limitations = ["The source workbook exposes only a single 56-channel raw sheet and no per-cycle analyte/concentration ground truth; classification/regression would require invented labels.", "The documentation describes 80 samples per exposure, but the workbook has 3800 rows; 47 complete 80-sample cycles plus 40 trailing samples were segmented as an explicit working assumption.", "Derivative-threshold and first-cycle template-correlation counts are algorithmic detections, not verified exposure onsets; the template threshold is fixed at 0.8 and no ground-truth timing is available."]
    return results, limitations


def _run_p5(records: list[Recording], out: Path) -> dict[str, Any]:
    labels = np.asarray([r.label for r in records], dtype=str)
    x_raw = np.vstack([_features(r.values, n_fft_bins=4) for r in records])
    x_sg = np.vstack([_features(np.column_stack([dsp.savitzky_golay(r.values[:, c], 9, 2, delta=0.2) for c in range(r.values.shape[1])]), n_fft_bins=4) for r in records])
    x_deriv = np.vstack([_features(np.column_stack([dsp.savitzky_golay(r.values[:, c], 9, 2, deriv=1, delta=0.2) for c in range(r.values.shape[1])]), n_fft_bins=4) for r in records])
    splitter = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    results = {"recordings": len(records), "class_counts": pd.Series(labels).value_counts().to_dict(), "features": {}}
    preds = {}
    for name, x in (("raw_450", x_raw), ("SG_derivative_per_V", x_deriv), ("SG_smoothed", x_sg)):
        summary, pred = _cv_classify(x, labels, estimator=LinearDiscriminantAnalysis(solver="lsqr", shrinkage="auto"), splitter=splitter)
        results["features"][name] = summary
        preds[name] = pred
    # PCA is fitted only to standardized full data for a descriptive visualization, not evaluation.
    pca = make_pipeline(StandardScaler(), PCA(n_components=2, random_state=SEED))
    projected = pca.fit_transform(x_raw)
    pd.DataFrame({"pc1": projected[:, 0], "pc2": projected[:, 1], "label": labels}).to_csv(out / "pca_coordinates.csv", index=False)
    fig, ax = plt.subplots(figsize=(8, 6), constrained_layout=True)
    for label in sorted(np.unique(labels)):
        selected = labels == label
        ax.scatter(projected[selected, 0], projected[selected, 1], label=label, s=22)
    ax.set(xlabel="PC1", ylabel="PC2", title="OB PCA (raw 450 sensor-voltage measurements)")
    ax.legend(ncol=2, fontsize=8)
    fig.savefig(out / "pca.png", dpi=140)
    plt.close(fig)
    _plot_confusion(labels, preds["SG_smoothed"], sorted(np.unique(labels)), out / "confusion_matrix.png", "OB: stratified 5-fold LDA")
    sample = records[0]
    _plot_recording(sample, out / "filter_and_spectrum.png", "OB sensor response over heating voltage", channel=0, filters={
        "SG(9,2)": dsp.savitzky_golay(sample.values[:, 0], 9, 2, delta=0.2),
        "MA(3)": dsp.moving_average(sample.values[:, 0], 3, boundary="reflect"),
    })
    return results


def _filename_targets(record: Recording) -> tuple[str | None, float | None]:
    match = re.search(r"-(.+?)-(\d+(?:\.\d+)?)\s*-?ppm(?:-|$)", record.recording_id, flags=re.IGNORECASE)
    if not match:
        match = re.search(r"-(.+?)-(\d+(?:\.\d+)?)ppm", record.recording_id, flags=re.IGNORECASE)
    return (match.group(1).lower(), float(match.group(2))) if match else (None, None)


def _run_p6(records: list[Recording], out: Path) -> tuple[dict[str, Any], list[str]]:
    source_n = SOURCE_COUNTS.get("P6", len(records))
    used_records = records
    counts = []
    labels: list[str] = []
    chemicals: list[str] = []
    concentrations: list[float] = []
    batches: list[str] = []
    features: list[np.ndarray] = []
    for record in used_records:
        values = record.values
        below = values < -1000
        exact = values == -5000
        runs = []
        for channel in range(values.shape[1]):
            positions = np.flatnonzero(exact[:, channel])
            if len(positions):
                boundaries = np.flatnonzero(np.diff(positions) > 1) + 1
                runs.extend(np.diff(np.r_[0, boundaries, len(positions)]).tolist())
        batch = Path(record.metadata["source_file"]).parent.name
        chemical, concentration = _filename_targets(record)
        counts.append({
            "recording_id": record.recording_id,
            "batch_folder": batch,
            "values_below_minus_1000": int(np.count_nonzero(below)),
            "fraction_values_below_minus_1000": float(np.mean(below)),
            "values_equal_minus_5000": int(np.count_nonzero(exact)),
            "longest_consecutive_minus5000_run": int(max(runs, default=0)),
            "filename_chemical_code": chemical,
            "filename_concentration_ppm": concentration,
        })
        # A robust level/trend descriptor is retained for process diagnosis, not semantic class inference.
        channel_features = []
        for channel in values.T:
            channel_features.extend([np.median(channel), np.quantile(channel, 0.1), np.quantile(channel, 0.9), np.std(channel)])
        features.append(np.asarray(channel_features))
        labels.append(f"{chemical}:{concentration:g}ppm" if chemical and concentration is not None else "")
        chemicals.append(chemical or "")
        concentrations.append(concentration if concentration is not None else np.nan)
        batches.append(batch)
    pd.DataFrame(counts).to_csv(out / "recording_quality.csv", index=False)
    features_array = np.vstack(features)
    pd.DataFrame(features_array).to_csv(out / "robust_channel_features.csv", index=False)
    filter_record = used_records[0]
    channel = 0
    raw = filter_record.values[:, channel]
    ma = dsp.moving_average(raw, 7, boundary="reflect")
    median = ndimage.median_filter(raw, size=7, mode="reflect")
    hampel = dsp.hampel_filter(raw, window_size=9, n_sigma=3)
    sg = dsp.savitzky_golay(raw, 11, 2)
    _plot_recording(filter_record, out / "filter_and_spectrum.png", "Calibration sample; raw and robust alternatives", channel=channel, filters={"MA7": ma, "median7": median, "Hampel9/3": hampel, "SG11,2": sg})
    pd.DataFrame([
        {"filter": name, "MAE_vs_raw": float(mean_absolute_error(raw, values)), "std": float(np.std(values)), "exact_minus5000_remaining": int(np.count_nonzero(values == -5000))}
        for name, values in (("MA7", ma), ("median7", median), ("Hampel9/3", hampel), ("SG11,2", sg))
    ]).to_csv(out / "filter_comparison.csv", index=False)
    sample_hold_count = 0
    sample_hold_total = 0
    for record in used_records:
        values = record.values
        sample_hold_count += int(np.count_nonzero(values[1:] == values[:-1]))
        sample_hold_total += int(values[1:].size)
    group_counts = pd.Series(batches).value_counts().to_dict()
    target_counts = pd.Series([item for item in labels if item]).value_counts().to_dict()
    batch_classes: dict[str, set[str]] = {}
    for batch, label in zip(batches, labels):
        if label:
            batch_classes.setdefault(batch, set()).add(label)
    overlap = set.intersection(*batch_classes.values()) if len(batch_classes) >= 2 else set()
    batch_validation: dict[str, Any] = {}
    if len(set(batches)) >= 2 and target_counts:
        x = features_array
        y_joint = np.asarray(labels, dtype=str)
        chemical_array = np.asarray(chemicals, dtype=str)
        batch_array = np.asarray(batches, dtype=str)
        out_of_fold_y: list[str] = []
        out_of_fold_pred: list[str] = []
        for train_batch, test_batch in ((sorted(set(batches))[0], sorted(set(batches))[1]), (sorted(set(batches))[1], sorted(set(batches))[0])):
            train = np.flatnonzero(batch_array == train_batch)
            test = np.flatnonzero(batch_array == test_batch)
            shared_classes = sorted(set(y_joint[train]) & set(y_joint[test]))
            train = train[np.isin(y_joint[train], shared_classes)]
            test = test[np.isin(y_joint[test], shared_classes)]
            model = make_pipeline(StandardScaler(), LinearDiscriminantAnalysis(solver="lsqr", shrinkage="auto"))
            model.fit(x[train], y_joint[train])
            prediction = np.asarray(model.predict(x[test]), dtype=str)
            batch_validation[f"{train_batch}_to_{test_batch}"] = {
                "train_recordings": int(len(train)),
                "test_recordings": int(len(test)),
                "shared_joint_classes": int(len(shared_classes)),
                **_class_metrics(y_joint[test], prediction, shared_classes),
            }
            out_of_fold_y.extend(y_joint[test].tolist())
            out_of_fold_pred.extend(prediction.tolist())
            scaler = StandardScaler().fit(x[train])
            z_train = scaler.transform(x[train])
            chem_train = chemical_array[train]
            silhouettes = (
                np.asarray(silhouette_samples(z_train, chem_train), dtype=float)
                if 1 < len(np.unique(chem_train)) < len(train)
                else np.zeros(len(train))
            )
            chem_silhouette = {
                chemical: float(np.mean(silhouettes[chem_train == chemical]))
                for chemical in np.unique(chem_train)
            }
            if len(chem_silhouette) >= 2:
                reference_choices = {
                    "high_silhouette": max(chem_silhouette, key=lambda chemical: chem_silhouette[chemical]),
                    "low_silhouette": min(chem_silhouette, key=lambda chemical: chem_silhouette[chemical]),
                }
                for choice, reference_chemical in reference_choices.items():
                    train_ref = train[chemical_array[train] == reference_chemical]
                    test_ref = test[chemical_array[test] == reference_chemical]
                    train_eval = train[chemical_array[train] != reference_chemical]
                    test_eval = test[chemical_array[test] != reference_chemical]
                    if not len(train_ref) or not len(test_ref) or not len(train_eval) or not len(test_eval):
                        continue
                    corrected_model = make_pipeline(StandardScaler(), LinearDiscriminantAnalysis(solver="lsqr", shrinkage="auto"))
                    corrected_model.fit(x[train_eval], y_joint[train_eval])
                    offset = np.median(x[test_ref], axis=0) - np.median(x[train_ref], axis=0)
                    pred_before = np.asarray(corrected_model.predict(x[test_eval]), dtype=str)
                    pred_after = np.asarray(corrected_model.predict(x[test_eval] - offset), dtype=str)
                    batch_validation.setdefault("reference_gas_adaptation", {}).setdefault(f"{train_batch}_to_{test_batch}", {})[choice] = {
                        "reference_chemical_code": reference_chemical,
                        "train_reference_records_excluded_from_model": int(len(train_ref)),
                        "held_out_reference_records_excluded_from_evaluation": int(len(test_ref)),
                        "silhouette_on_train_only": chem_silhouette[reference_chemical],
                        "offset_estimated_only_from_designated_reference_records": True,
                        "before": _class_metrics(y_joint[test_eval], pred_before, sorted(np.unique(y_joint[test_eval]))),
                        "after": _class_metrics(y_joint[test_eval], pred_after, sorted(np.unique(y_joint[test_eval]))),
                    }
        if out_of_fold_y:
            _plot_confusion(np.asarray(out_of_fold_y), np.asarray(out_of_fold_pred), sorted(set(out_of_fold_y) | set(out_of_fold_pred)), out / "batch_confusion_matrix.png", "Calibration: train one folder, test the other")
    results: dict[str, Any] = {
        "recordings_processed": len(used_records),
        "source_recordings_total": source_n,
        "recordings_with_any_value_below_minus_1000": int(sum(row["values_below_minus_1000"] > 0 for row in counts)),
        "fraction_recordings_with_any_value_below_minus_1000": float(sum(row["values_below_minus_1000"] > 0 for row in counts) / len(used_records)),
        "recordings_with_exact_minus5000": int(sum(row["values_equal_minus_5000"] > 0 for row in counts)),
        "fraction_recordings_with_exact_minus5000": float(sum(row["values_equal_minus_5000"] > 0 for row in counts) / len(used_records)),
        "batch_folder_counts": group_counts,
        "filename_class_counts": target_counts,
        "filename_classes_shared_across_folders": sorted(overlap),
        "folder_names_are_source_metadata_not_interpreted_as_semantic_batch_labels": True,
        "sample_hold_fraction_all_channels": sample_hold_count / sample_hold_total if sample_hold_total else None,
        "cross_folder_classification": batch_validation,
    }
    limitations = []
    if not target_counts:
        limitations.append("Chemical/concentration labels were not recoverable from the inspected filename pattern; the raw TXT metadata columns are not mapped by the supplied documentation, so classification and cross-batch score were not fabricated.")
    if len(batch_classes) < 2 or not overlap:
        limitations.append("No verified shared filename classes exist across both source folders; train-folder/test-folder classification cannot be evaluated without confirmed target labels.")
    limitations.append(f"Full denominator is {source_n} source recordings; smoke-run denominator is {len(used_records)} and is recorded separately.")
    return results, limitations


def _regression_features(values: np.ndarray) -> np.ndarray:
    data = np.asarray(values, dtype=float)
    descriptors = []
    for channel in data.T:
        peak = float(np.max(np.abs(channel)))
        area = float(np.trapezoid(np.abs(channel)))
        descriptors.extend([np.log1p(peak), np.log1p(area), float(np.argmax(np.abs(channel)) / max(len(channel) - 1, 1))])
    return np.r_[_features(data, n_fft_bins=16), descriptors]


def _run_p7(records: list[Recording], out: Path) -> dict[str, Any]:
    # Each record is one unique concentration/Label mixture; samples from a record are never split.
    variants: dict[str, np.ndarray] = {}
    for name in ("raw", "MA21", "SG21_2"):
        signal_matrices = []
        for record in records:
            if name == "raw":
                filtered = record.values
            elif name == "MA21":
                filtered = np.column_stack([dsp.moving_average(record.values[:, c], 21, boundary="reflect") for c in range(record.values.shape[1])])
            else:
                filtered = np.column_stack([dsp.savitzky_golay(record.values[:, c], 21, 2) for c in range(record.values.shape[1])])
            signal_matrices.append(_regression_features(filtered))
        variants[name] = np.vstack(signal_matrices)
    y = np.asarray([[r.metadata["gas_a"], r.metadata["gas_b"]] for r in records], dtype=float)
    groups = np.asarray([f"{r.metadata['gas_a']}_{r.metadata['gas_b']}_{r.label}" for r in records])
    loo = LeaveOneGroupOut()
    predictions: dict[str, np.ndarray] = {}
    metrics: dict[str, Any] = {}
    for name, x in variants.items():
        prediction = np.empty_like(y)
        for train, test in loo.split(x, y, groups):
            model = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
            model.fit(x[train], y[train])
            prediction[test] = model.predict(x[test])
        predictions[name] = prediction
        per_gas = {}
        for column, gas in enumerate(("NH3_Gas_A", "H2_Gas_B")):
            residual = prediction[:, column] - y[:, column]
            per_gas[gas] = {
                "R2": float(r2_score(y[:, column], prediction[:, column])),
                "RMSE_ppm": float(np.sqrt(mean_squared_error(y[:, column], prediction[:, column]))),
                "MAE_ppm": float(mean_absolute_error(y[:, column], prediction[:, column])),
                "held_out_residual_percentiles_ppm": np.quantile(residual, [0.025, 0.5, 0.975]).tolist(),
            }
        metrics[name] = per_gas
    main_prediction = predictions["SG21_2"]
    pd.DataFrame({
        "recording_id": [r.recording_id for r in records],
        "label": [r.label for r in records],
        "actual_Gas_A_ppm": y[:, 0],
        "predicted_Gas_A_ppm": main_prediction[:, 0],
        "actual_Gas_B_ppm": y[:, 1],
        "predicted_Gas_B_ppm": main_prediction[:, 1],
    }).to_csv(out / "loo_predictions.csv", index=False)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), constrained_layout=True)
    for name, prediction in predictions.items():
        for column, gas in enumerate(("NH3", "H2")):
            axes[column].scatter(y[:, column], prediction[:, column], alpha=0.6, label=name)
    for column, gas in enumerate(("NH3", "H2")):
        bounds = [min(y[:, column].min(), main_prediction[:, column].min()), max(y[:, column].max(), main_prediction[:, column].max())]
        axes[column].plot(bounds, bounds, "k--")
        axes[column].set(xlabel=f"Actual {gas} (ppm)", ylabel=f"LOO predicted {gas} (ppm)", title=f"{gas}: raw, MA21, SG21")
        axes[column].legend(fontsize=8)
    fig.savefig(out / "regression_filter_comparison.png", dpi=140)
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), constrained_layout=True)
    for column, gas in enumerate(("NH3", "H2")):
        axes[column].scatter(y[:, column], main_prediction[:, column], alpha=0.75)
        bounds = [min(y[:, column].min(), main_prediction[:, column].min()), max(y[:, column].max(), main_prediction[:, column].max())]
        axes[column].plot(bounds, bounds, "k--")
        axes[column].set(xlabel=f"Actual {gas} (ppm)", ylabel=f"LOO predicted {gas} (ppm)", title=f"{gas}: R2={metrics['SG21_2']['NH3_Gas_A' if column == 0 else 'H2_Gas_B']['R2']:.3f}")
    fig.savefig(out / "regression_predictions.png", dpi=140)
    plt.close(fig)
    lowest = min(records, key=lambda r: r.metadata["gas_a"] + r.metadata["gas_b"])
    highest = max(records, key=lambda r: r.metadata["gas_a"] + r.metadata["gas_b"])
    f0, p0 = dsp.welch(lowest.values[:, 0], fs=1.0, nperseg=256)
    f1, p1 = dsp.welch(highest.values[:, 0], fs=1.0, nperseg=256)
    fig, ax = plt.subplots(figsize=(8, 4), constrained_layout=True)
    ax.semilogy(f0, np.maximum(p0, 1e-15), label=f"lowest sum: {lowest.metadata['gas_a'] + lowest.metadata['gas_b']:g} ppm")
    ax.semilogy(f1, np.maximum(p1, 1e-15), label=f"highest sum: {highest.metadata['gas_a'] + highest.metadata['gas_b']:g} ppm")
    ax.set(xlabel="Frequency (cycles/sample; fs unknown)", ylabel="PSD", title="NH3/H2 mixture spectra")
    ax.legend()
    fig.savefig(out / "mixture_spectra.png", dpi=140)
    plt.close(fig)
    sample = records[0]
    _plot_recording(sample, out / "filter_and_spectrum.png", "NH3/H2 sensor feature 1", channel=0, filters={
        "MA21": dsp.moving_average(sample.values[:, 0], 21, boundary="reflect"),
        "SG21,2": dsp.savitzky_golay(sample.values[:, 0], 21, 2),
    })
    rng = np.random.default_rng(SEED)
    stressed_prediction = np.empty_like(y)
    for train, test in loo.split(variants["SG21_2"], y, groups):
        model = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
        model.fit(variants["SG21_2"][train], y[train])
        train_scale = np.std(np.concatenate([records[index].values for index in train], axis=0), axis=0, ddof=1)
        for index in test:
            source = records[index].values
            noise = rng.normal(0.0, 0.01 * train_scale, size=source.shape)
            drift = np.linspace(0.0, 0.05, len(source))[:, None] * train_scale[None, :]
            stressed = source + noise + drift
            filtered = np.column_stack([dsp.savitzky_golay(stressed[:, c], 21, 2) for c in range(stressed.shape[1])])
            stressed_prediction[index] = model.predict(_regression_features(filtered)[None, :])[0]
    robustness = {}
    for column, gas in enumerate(("NH3_Gas_A", "H2_Gas_B")):
        robustness[gas] = {
            "RMSE_ppm": float(np.sqrt(mean_squared_error(y[:, column], stressed_prediction[:, column]))),
            "MAE_ppm": float(mean_absolute_error(y[:, column], stressed_prediction[:, column])),
        }
    return {
        "mixtures": len(records),
        "split": "leave-one-concentration-mixture-out; all 1501 within-record samples remain in one mixture group",
        "scaling": "StandardScaler fit separately inside each leave-one-mixture-out training fold",
        "model": "multi-output Ridge(alpha=1)",
        "metrics_by_filter": metrics,
        "uncertainty": "2.5/50/97.5th percentiles of held-out mixture residuals; descriptive with 35 mixtures, not a population confidence interval",
        "synthetic_noise_and_drift": {"seed": SEED, "noise_sd": "1% of per-channel training-sample SD", "drift": "linear 0-to-5% of per-channel training-sample SD over each held-out record", "metrics": robustness},
        "targets": {"Gas A": "NH3 ppm", "Gas B": "H2 ppm"},
    }


def _run_p8(records: list[Recording], out: Path) -> tuple[dict[str, Any], list[str]]:
    objects: dict[tuple[str, str], dict[str, Recording]] = {}
    for record in records:
        sensor = Path(record.metadata["source_file"]).stem
        key = (record.metadata["commodity"], record.metadata["object_id"])
        objects.setdefault(key, {})[sensor] = record

    def split_sessions(record: Recording) -> dict[str, np.ndarray]:
        timestamps = pd.to_datetime(record.metadata["created_at_utc_s"], unit="s", utc=True)
        dates = timestamps.strftime("%Y-%m-%d").to_numpy()
        return {day: np.flatnonzero(dates == day) for day in sorted(set(dates))}

    def source_label(record: Recording, indices: np.ndarray) -> tuple[str | None, bool]:
        sequence = record.metadata["label_sequence"]
        if not sequence:
            return None, False
        session_labels = [
            str(sequence[index]).strip()
            for index in indices
            if str(sequence[index]).strip().lower() not in {"", "nan", "none"}
        ]
        if not session_labels:
            return None, False
        counts = pd.Series(session_labels).value_counts()
        if len(counts) > 1 and counts.iloc[0] == counts.iloc[1]:
            return None, True
        return str(counts.index[0]), False

    def temporal_summary(values: np.ndarray) -> np.ndarray:
        data = np.asarray(values, dtype=float)
        if data.ndim == 1:
            data = data[:, None]
        data = data[np.all(np.isfinite(data), axis=1)]
        if not len(data):
            raise ValueError("fruit session features require finite observations")
        features: list[float] = []
        for channel in data.T:
            q10, median, q90 = np.quantile(channel, [0.1, 0.5, 0.9])
            features.extend(
                [
                    float(median),
                    float(q90 - q10),
                    float(np.median(np.abs(channel - median))),
                    float(np.std(channel)),
                ]
            )
        return np.asarray(features, dtype=float)

    required_gas_sensors = {"mq135-gas", "mq4-gas", "tgs2602-gas"}
    modality_x: dict[str, list[np.ndarray]] = {"gas_only": [], "NIR_only": [], "fusion": []}
    y = []
    groups = []
    evaluated_sessions: list[dict[str, str]] = []
    manifest: list[dict[str, Any]] = []
    session_gap_seconds: list[float] = []
    all_gap_seconds: list[float] = []
    day_boundary_gaps = 0
    common_sessions = 0
    labeled_sessions = 0
    ambiguous_label_sessions = 0
    objects_with_multiple_sessions = 0
    incomplete_objects = 0

    for key, sensors in objects.items():
        session_maps = {name: split_sessions(record) for name, record in sensors.items()}
        for record in sensors.values():
            timestamps = np.asarray(record.metadata["created_at_utc_s"], dtype=float)
            if len(timestamps) > 1:
                gaps = np.diff(timestamps)
                all_gap_seconds.extend(gaps.tolist())
                dates = pd.to_datetime(timestamps, unit="s", utc=True).strftime("%Y-%m-%d").to_numpy()
                day_boundary_gaps += int(np.sum(dates[1:] != dates[:-1]))
        all_days = set().union(*(set(days) for days in session_maps.values()))
        required_sensors = [
            name for name in sensors
            if any(sensor_id in name for sensor_id in required_gas_sensors) or "as7263-nir" in name
        ]
        gas_names = sorted(name for name in required_sensors if "gas-" in name)
        nir_names = sorted(name for name in required_sensors if "as7263-nir" in name)
        complete_sensor_set = (
            len(gas_names) == 3
            and len(nir_names) == 1
            and {name.split("-gas-", 1)[0] + "-gas" for name in gas_names} == required_gas_sensors
        )
        if not complete_sensor_set:
            incomplete_objects += 1
        common_days = set.intersection(*(set(session_maps[name]) for name in required_sensors)) if complete_sensor_set else set()
        if len(common_days) > 1:
            objects_with_multiple_sessions += 1

        for day in sorted(all_days):
            available_names = [name for name in required_sensors if day in session_maps[name]]
            day_record: dict[str, Any] = {
                "commodity": key[0],
                "object_id": key[1],
                "session_day_utc": day,
                "sensor_count": len(available_names),
                "gas_sensors": sum("gas-" in name for name in available_names),
                "nir_sensors": sum("as7263-nir" in name for name in available_names),
                "gas_NIR_complete": day in common_days,
                "label": None,
                "has_label": False,
            }
            day_labels: list[str] = []
            ambiguous_source_label = False
            session_features: dict[str, np.ndarray] = {}
            for name in available_names:
                record = sensors[name]
                indices = session_maps[name][day]
                times = np.asarray(record.metadata["created_at_utc_s"], dtype=float)[indices]
                day_feed_ids = sorted({
                    feed_id
                    for feed_id in np.asarray(record.metadata["feed_id_sequence"], dtype=object)[indices]
                    if feed_id is not None
                })
                day_record[f"{name}_feed_ids"] = "|".join(map(str, day_feed_ids))
                day_record[f"{name}_observations"] = len(indices)
                day_record[f"{name}_start_utc"] = pd.to_datetime(times.min(), unit="s", utc=True).isoformat()
                day_record[f"{name}_end_utc"] = pd.to_datetime(times.max(), unit="s", utc=True).isoformat()
                if len(times) > 1:
                    session_gap_seconds.extend(np.diff(times).tolist())
                label, source_tie = source_label(record, indices)
                ambiguous_source_label = ambiguous_source_label or source_tie
                if label:
                    day_labels.append(label)
                if "gas-" in name:
                    session_features[name] = temporal_summary(record.values[indices])
                elif "as7263-nir" in name:
                    nir_values = record.values[indices]
                    finite = nir_values[np.all(np.isfinite(nir_values), axis=1)]
                    if len(finite):
                        session_features[name] = np.r_[
                            np.median(finite, axis=0),
                            np.quantile(finite, 0.9, axis=0) - np.quantile(finite, 0.1, axis=0),
                        ]

            distinct_labels = sorted(set(day_labels))
            label = distinct_labels[0] if len(distinct_labels) == 1 and not ambiguous_source_label else None
            if len(distinct_labels) > 1 or ambiguous_source_label:
                ambiguous_label_sessions += 1
            day_record["label"] = label
            day_record["has_label"] = label is not None
            manifest.append(day_record)

            if day in common_days:
                common_sessions += 1
            if label is None or day not in common_days:
                continue
            if not all(name in session_features for name in gas_names + nir_names):
                continue
            gas_feature = np.concatenate([session_features[name] for name in gas_names])
            nir_feature = session_features[nir_names[0]]
            modality_x["gas_only"].append(gas_feature)
            modality_x["NIR_only"].append(nir_feature)
            modality_x["fusion"].append(np.r_[gas_feature, nir_feature])
            y.append(label)
            groups.append(f"{key[0]}_{key[1]}")
            evaluated_sessions.append(
                {"group": groups[-1], "session_day_utc": day, "label": label}
            )
            labeled_sessions += 1

    pd.DataFrame(manifest).to_csv(out / "object_sensor_coverage.csv", index=False)
    labels = sorted(set(y))
    results: dict[str, Any] = {
        "objects": len(objects),
        "objects_with_complete_four_sensor_set": len(objects) - incomplete_objects,
        "objects_with_multiple_common_utc_day_sessions": objects_with_multiple_sessions,
        "common_object_day_sessions": common_sessions,
        "labeled_object_day_sessions_with_full_modalities": labeled_sessions,
        "distinct_labeled_object_groups": len(set(groups)),
        "ambiguous_label_sessions_excluded": ambiguous_label_sessions,
        "label_counts": pd.Series(y).value_counts().to_dict(),
        "session_segmentation": "one UTC calendar day per object and sensor; 4-way joins require a matching date. No timestamps are interpolated or FFTs computed for the irregular sensor streams.",
        "source_matching": "commodity + object_id + UTC calendar date; feed_id is recorded per sensor, not treated as a cross-sensor key.",
        "label_scope": "daily modal source label per sensor; session labels are used only when available sensor labels agree; ties and conflicts are excluded.",
        "within_session_adjacent_gap_seconds": {
            "median": float(np.median(session_gap_seconds)) if session_gap_seconds else None,
            "p95": float(np.quantile(session_gap_seconds, 0.95)) if session_gap_seconds else None,
            "maximum": float(np.max(session_gap_seconds)) if session_gap_seconds else None,
        },
        "all_record_adjacent_gap_seconds": {
            "median": float(np.median(all_gap_seconds)) if all_gap_seconds else None,
            "p95": float(np.quantile(all_gap_seconds, 0.95)) if all_gap_seconds else None,
            "maximum": float(np.max(all_gap_seconds)) if all_gap_seconds else None,
            "cross_utc_day_gaps": day_boundary_gaps,
        },
    }
    if len(y) >= 2 and len(np.unique(y)) >= 2 and len(set(groups)) >= 2:
        y_arr = np.asarray(y)
        group_arr = np.asarray(groups)
        results["classification"] = {}
        for name, matrices in modality_x.items():
            x = np.vstack(matrices)
            summary, pred, folds = _group_cv_classify(x, y_arr, group_arr, KNeighborsClassifier(n_neighbors=1))
            results["classification"][name] = summary
            folds.to_csv(out / f"leave_one_object_out_{name}.csv", index=False)
            if name == "fusion":
                _plot_confusion(
                    y_arr,
                    pred,
                    labels,
                    out / "confusion_matrix.png",
                    "Fruit date-session LOO by object; gas + NIR",
                )
        pd.DataFrame(evaluated_sessions).to_csv(out / "labelled_object_day_manifest.csv", index=False)
    sample = records[0]
    sample_sessions = split_sessions(sample)
    sample_day = sorted(sample_sessions)[0]
    sample_indices = sample_sessions[sample_day]
    sample_times = np.asarray(sample.metadata["created_at_utc_s"], dtype=float)[sample_indices]
    daily_sample = Recording(
        recording_id=f"{sample.recording_id}_{sample_day}",
        axis=sample_times - sample_times[0],
        values=sample.values[sample_indices],
        channel_names=sample.channel_names,
        fs_hz=None,
        axis_unit="s",
        metadata=sample.metadata,
        group_id=sample.group_id,
        label=sample.label,
    )
    _plot_recording(
        daily_sample,
        out / "filter_and_spectrum.png",
        f"Fruit daily sensor session ({sample_day} UTC)",
    )
    positive_gaps = np.asarray(all_gap_seconds, dtype=float)
    positive_gaps = positive_gaps[positive_gaps > 0]
    fig, ax = plt.subplots(figsize=(9, 5), constrained_layout=True)
    gap_bins: list[float] = []
    if len(positive_gaps):
        if positive_gaps.min() < positive_gaps.max():
            gap_bins = [float(value) for value in np.logspace(np.log10(positive_gaps.min()), np.log10(positive_gaps.max()), 36)]
        else:
            gap_bins = [float(positive_gaps[0] * 0.9), float(positive_gaps[0] * 1.1)]
        ax.hist(positive_gaps, bins=gap_bins, color="#4477aa")
        ax.set_xscale("log")
        ax.axvline(86400, color="#cc6677", linestyle="--", label="UTC day boundary (86,400 s)")
        ax.legend()
    ax.set_xlabel("Adjacent-observation gap (seconds, log scale)")
    ax.set_ylabel("Count across sensor recordings")
    ax.set_title("Fruit timestamp-gap distribution; sessions split at UTC date")
    fig.savefig(out / "timestamp_gap_distribution.png", dpi=140)
    plt.close(fig)
    limitations = [
        f"Supervised evaluation includes {labeled_sessions} labeled object-day sessions from {len(set(groups))} distinct objects; all sessions from an object are held out together.",
        "Daily labels use the mode of source-provided labels within each sensor and UTC date, and are retained only when all available sensor labels agree and no sensor has a tied label mode; ambiguous sessions are excluded.",
        "Sensor feeds have distinct feed_id values, so cross-sensor matching uses the documented commodity, object ID, and common UTC date rather than feed_id.",
        "Irregular sampling is not resampled and no FFT is applied. Gas features are within-day robust time-domain summaries; NIR features are per-band daily medians and spreads.",
    ]
    return results, limitations


RUNNERS: dict[str, Callable[..., Any]] = {
    "P1": _run_p1,
    "P2": _run_p2,
    "P3": _run_p3,
    "P4": _run_p4,
    "P5": _run_p5,
    "P6": _run_p6,
    "P7": _run_p7,
    "P8": _run_p8,
}


def run_project(project_id: str, *, smoke: bool = False) -> dict[str, Any]:
    if project_id not in PROJECTS:
        raise ValueError(f"Unknown project: {project_id}")
    started = time.perf_counter()
    out = _project_dir(project_id)
    out.mkdir(parents=True, exist_ok=True)
    records = _records(project_id, smoke)
    limitations: list[str] = []
    runner = RUNNERS[project_id]
    if project_id == "P4":
        results, limitations = runner(records, out)
    elif project_id in {"P6", "P8"}:
        results, limitations = runner(records, out)
    elif project_id in {"P2", "P3"}:
        results = runner(records, out)
    else:
        results = runner(records, out)
    results["runtime_seconds"] = round(time.perf_counter() - started, 3)
    results["smoke_mode"] = smoke
    _save_json(out / "metrics.json", results)
    title = f"{project_id}: {PROJECTS[project_id][0]}"
    methods = {
        "P1": "Compare raw, moving average (15/61 min) and Savitzky-Golay signals. LDA uses 10-minute-strided samples and leave-one-beef-cut-out validation; TVC and categorical labels remain source targets.",
        "P2": "Per-record temporal/spectral descriptors with raw, MA(11), SG(11,2), k-NN (k=5), shrinkage LDA, stratified 5-fold validation, and paired 1%-feature-scale synthetic dither.",
        "P3": "Binary classification on 30/60/120/300-second prefixes with raw, SG(11,2), causal Butterworth(4, 0.03 Hz), and first-order dynamic compensation c_hat[n]=y[n]+tau*dy/dt (fixed tau=6 s from the module example). Stratified folds; derivatives use only the tested prefix and augmented-source lineage is unavailable.",
        "P4": "Segment the 56 channels into complete 80-sample cycles; compare SG(9,2) derivative detections at 4x-MAD with normalized correlation peaks against the first-cycle template. Threshold counts are algorithmic only without onset ground truth; Welch/STFT retain the documented 30-second sample interval.",
        "P5": "Compare raw 450-value patterns, SG smoothing and SG derivative per 0.2 V. Shrinkage LDA uses stratified 5-fold CV; PCA is descriptive only.",
        "P6": "Audit values below -1000 and exact -5000; compare MA(7), median(7), Hampel(9,3) and SG(11,2). Chemical labels are parsed from filenames only if the pattern is explicit.",
        "P7": "Per-mixture temporal/spectral features with multi-output Ridge(alpha=1) and leave-one-concentration-mixture-out validation; standardization is inside each fold.",
        "P8": "Convert source timestamps to UTC epoch seconds, split sensor streams by UTC date, and join only common commodity/object/date sessions. Use daily modal source labels after sensor agreement; describe gas streams with time-domain robust summaries and six-band NIR with per-band medians/spreads. No interpolation or FFT is applied to irregular streams. Compare gas-only, NIR-only and fusion 1-NN with scaling inside leave-one-object-out folds.",
    }[project_id]
    _write_analysis(out, title, methods, results, limitations)
    return results
