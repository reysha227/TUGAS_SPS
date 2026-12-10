"""Generate traceable Markdown technical reports from measured project outputs."""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

from enose_sps.projects import PROJECTS


def _number(value: Any, digits: int = 4) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, (int, float)):
        return f"{value:.{digits}f}" if isinstance(value, float) else str(value)
    return str(value)


def _percent(value: Any) -> str:
    return _number(value * 100 if isinstance(value, (int, float)) else None, 2)


def _table(headers: list[str], rows: list[list[Any]]) -> str:
    if not rows:
        return "_No measured rows available._"
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    lines.extend("| " + " | ".join(str(item) for item in row) + " |" for row in rows)
    return "\n".join(lines)


def _metrics_table(project: str, metrics: dict[str, Any]) -> str:
    rows: list[list[Any]] = []
    if project == "P1":
        for filter_name, result in metrics.get("filters", {}).items():
            rows.append([filter_name, _number(result.get("accuracy")), _number(result.get("balanced_accuracy")), _number(result.get("macro_f1")), _number(result.get("group_std_accuracy"))])
        block = "**Classification: leave-one-cut-out**\n\n" + _table(["Input", "Accuracy", "Balanced accuracy", "Macro-F1", "Cut SD"], rows)
        regression = metrics.get("TVC_regression", {})
        reg_rows = [[name, _number(value.get("R2")), _number(value.get("MAE")), _number(value.get("RMSE"))] for name, value in regression.items()]
        return block + "\n\n**TVC regression**\n\n" + _table(["Input", "R²", "MAE", "RMSE"], reg_rows)
    if project == "P2":
        for variant, models in metrics.get("features", {}).items():
            for model, result in models.items():
                rows.append([variant, model, _number(result.get("accuracy")), _number(result.get("balanced_accuracy")), _number(result.get("macro_f1")), _number(result.get("fold_std_accuracy"))])
        return _table(["Features", "Model", "Accuracy", "Balanced accuracy", "Macro-F1", "Fold SD"], rows)
    if project == "P3":
        for duration, methods in metrics.get("prefix_seconds", {}).items():
            for method, result in methods.items():
                rows.append([f"{duration} s", method, _number(result.get("accuracy")), _number(result.get("balanced_accuracy")), _number(result.get("macro_f1")), _number(result.get("fold_std_accuracy"))])
        return _table(["Prefix", "Method", "Accuracy", "Balanced accuracy", "Macro-F1", "Fold SD"], rows)
    if project == "P4":
        return _table(
            ["Measure", "Observed value"],
            [
                ["Recording samples", metrics.get("recording_samples")],
                ["Channels", metrics.get("channels")],
                ["Complete 80-sample cycles", metrics.get("complete_cycles")],
                ["Trailing samples excluded", metrics.get("trailing_samples_excluded_from_cycle_analysis")],
                ["Mean derivative-threshold detections per cycle/channel", _number(metrics.get("mean_onsets_per_channel_cycle"))],
                ["Mean first-cycle template matches per channel", _number(metrics.get("template_correlation", {}).get("mean_matches_per_channel"))],
                ["Normalized template-correlation threshold", _number(metrics.get("template_correlation", {}).get("normalized_correlation_threshold"))],
                ["Supervised model", "Not run; no source ground truth"],
            ],
        )
    if project == "P5":
        for variant, result in metrics.get("features", {}).items():
            rows.append([variant, _number(result.get("accuracy")), _number(result.get("balanced_accuracy")), _number(result.get("macro_f1")), _number(result.get("fold_std_accuracy"))])
        return _table(["Representation", "Accuracy", "Balanced accuracy", "Macro-F1", "Fold SD"], rows)
    if project == "P6":
        rows = [
            ["Source recordings", metrics.get("source_recordings_total")],
            ["Processed recordings", metrics.get("recordings_processed")],
            ["Any value < -1000", f"{metrics.get('recordings_with_any_value_below_minus_1000')}/{metrics.get('source_recordings_total')} ({_percent(metrics.get('fraction_recordings_with_any_value_below_minus_1000'))}%)"],
            ["Any exact -5000", f"{metrics.get('recordings_with_exact_minus5000')}/{metrics.get('source_recordings_total')} ({_percent(metrics.get('fraction_recordings_with_exact_minus5000'))}%)"],
            ["Filename chemical/concentration classes", len(metrics.get("filename_class_counts", {}))],
            ["Shared classes across source folders", len(metrics.get("filename_classes_shared_across_folders", []))],
        ]
        return _table(["Audit measure", "Observed value"], rows) + "\n\n**Cross-folder and reference-gas results**\n\n```json\n" + json.dumps(metrics.get("cross_folder_classification", {}), indent=2, ensure_ascii=False) + "\n```"
    if project == "P7":
        for variant, gases in metrics.get("metrics_by_filter", {}).items():
            for gas, result in gases.items():
                rows.append([variant, gas, _number(result.get("R2")), _number(result.get("RMSE_ppm")), _number(result.get("MAE_ppm")), str([round(x, 3) for x in result.get("held_out_residual_percentiles_ppm", [])])])
        return _table(["Filter", "Target", "R²", "RMSE (ppm)", "MAE (ppm)", "Residual p2.5/50/97.5"], rows)
    if project == "P8":
        for modality, result in metrics.get("classification", {}).items():
            rows.append([modality, _number(result.get("accuracy")), _number(result.get("balanced_accuracy")), _number(result.get("macro_f1")), _number(result.get("group_std_accuracy"))])
        return (
            _table(["Features", "Accuracy", "Balanced accuracy", "Macro-F1", "Object SD"], rows)
            + "\n\n"
            + _table(
                ["Coverage", "Count"],
                [
                    ["All matched objects", metrics.get("objects")],
                    ["Complete 3-gas + NIR sets", metrics.get("objects_with_complete_four_sensor_set")],
                    ["Common object-day sessions", metrics.get("common_object_day_sessions")],
                    ["Labeled full-modality object-day sessions", metrics.get("labeled_object_day_sessions_with_full_modalities")],
                    ["Ambiguous-label sessions excluded", metrics.get("ambiguous_label_sessions_excluded")],
                    ["Distinct labeled object groups", metrics.get("distinct_labeled_object_groups")],
                ],
            )
            + "\n\n**Source-provided classes:** "
            + ", ".join(f"{label} ({count})" for label, count in metrics.get("label_counts", {}).items())
        )
    return "_No metrics available._"


def _project_report(project: str, dataset: str, folder: str, metrics: dict[str, Any], analysis: str) -> str:
    out = ROOT / "outputs" / folder
    limitations = metrics.get("limitations", [])
    figure = f"../outputs/{folder}/filter_and_spectrum.png"
    figure_caption = "Raw/filter and frequency-domain figure"
    feature_method = (
        "Feature vectors use temporal and, where sampling permits, spectral descriptors. "
        "Standardization and model fitting are performed inside each validation fold. "
        "Group-aware or leave-one-mixture-out validation is used where record identity defines the experiment unit."
    )
    if project == "P8":
        figure_caption = "Representative daily raw sensor trace; no FFT is applied"
        feature_method += (
            " P8 uses within-day time-domain gas summaries and per-band NIR statistics; "
            "irregular streams are neither interpolated nor transformed with an FFT."
        )
    confusion = out / "confusion_matrix.png"
    sections = [
        f"# {project}: {dataset}",
        "",
        f"**Run type:** {'smoke/development subset' if metrics.get('smoke_mode') else 'full local dataset'}  ",
        f"**Measured runtime:** {metrics.get('runtime_seconds', 'n/a')} s  ",
        f"**Seed:** 42 where stochastic model validation or perturbation is used",
        "",
        "## Objective and provenance",
        f"This report is generated from the local data and actual output files for `{dataset}`. Raw files were read-only. Source labels are retained as supplied; where annotations are absent, supervised scores are omitted.",
        "",
        "## Signal-processing method",
        "For a finite impulse response kernel, linear convolution is",
        "",
        "$$y[n]=\\sum_k x[k]h[n-k].$$",
        "",
        "Smoothing alternatives are compared on the same recorded channels. Frequency plots use the documented sampling axis only; where physical sampling frequency is absent, the report uses cycles/sample or cycles/axis-unit rather than claiming Hz. Spectral bin spacing is $\\Delta f=f_s/N$; zero padding interpolates the DFT grid but does not add physical resolution.",
        "",
        feature_method,
        "",
        "The classification measures are accuracy, balanced accuracy and macro-F1; regression uses $R^2$, RMSE and MAE. Fold/group variability is reported when it is meaningful. These measures describe only the observed data and split.",
        "",
        "## Dataset-specific method and validation",
        analysis,
        "",
        "## Measured results",
        _metrics_table(project, metrics),
        "",
        "## Figures and machine-readable outputs",
        f"![{figure_caption}]({figure})",
        "",
        f"- Metrics: [metrics.json](../outputs/{folder}/metrics.json)",
        f"- Project analysis: [analysis.md](../outputs/{folder}/analysis.md)",
        "- Additional per-project CSV tables and figures are stored alongside these files.",
    ]
    if project == "P8" and (out / "timestamp_gap_distribution.png").is_file():
        sections.extend(
            [
                "",
                "![Observed UTC timestamp gaps used to inspect daily session boundaries](../outputs/P8_fruit/timestamp_gap_distribution.png)",
            ]
        )
    secondary_figures = {
        "P2": [("DFT windowing and zero-padding comparison", "dft_window_padding.png")],
        "P4": [("Full-record short-time Fourier transform", "stft.png")],
        "P5": [("Descriptive PCA projection", "pca.png")],
        "P7": [
            ("Held-out-mixture regression predictions", "regression_predictions.png"),
            ("Filter comparison on predicted responses", "regression_filter_comparison.png"),
            ("Example mixture spectra", "mixture_spectra.png"),
        ],
    }
    for caption, filename in secondary_figures.get(project, []):
        if (out / filename).is_file():
            sections.extend(["", f"![{caption}](../outputs/{folder}/{filename})"])
    if confusion.is_file():
        sections.extend(["", f"![Confusion matrix](../outputs/{folder}/confusion_matrix.png)"])
    elif project == "P6" and (out / "batch_confusion_matrix.png").is_file():
        sections.extend(["", f"![Batch-held-out confusion matrix](../outputs/{folder}/batch_confusion_matrix.png)"])
    sections.extend(["", "## Interpretation", _interpretation(project, metrics)])
    sections.extend(["", "## Limitations"])
    sections.extend(f"- {item}" for item in limitations)
    sections.extend(["", "## Reproduction", f"`python scripts/run_all.py --project {project}`", ""])
    return "\n".join(sections)


def _interpretation(project: str, metrics: dict[str, Any]) -> str:
    if project == "P1":
        chosen = metrics.get("filters", {}).get("MA15", {})
        reg = metrics.get("TVC_regression", {}).get("MA15", {})
        return f"MA(15) leave-one-cut-out accuracy was {_number(chosen.get('accuracy'))} (cut-level SD {_number(chosen.get('group_std_accuracy'))}); TVC regression R² was {_number(reg.get('R2'))} with MAE {_number(reg.get('MAE'))}. Compare against the raw and MA(61)/SG alternatives in the table: a smoother is not assumed to improve prediction."
    if project == "P2":
        return "The paired dither evaluation perturbs held-out records only; no perturbed twin of a test recording is inserted in its training fold. Compare LDA and k-NN across raw, MA and SG representations; the observed ranking is dataset-specific and does not establish a universal smoothing benefit."
    if project == "P3":
        return f"Prefix-duration scores are measured from the first {metrics.get('prefix_seconds', {}).keys()} seconds only. Butterworth causal output is used for online-style features, while filtfilt is shown only as an offline signal comparison; it is not used to compute prefix-validation results. Source lineage for augmented samples is unavailable."
    if project == "P4":
        return f"The measured file yields {metrics.get('complete_cycles')} complete 80-sample blocks and {metrics.get('trailing_samples_excluded_from_cycle_analysis')} remaining samples. The SG-derivative and normalized first-cycle correlation methods provide algorithmic counts only; no ground-truth onset times or cycle labels exist for validating either method."
    if project == "P5":
        result = metrics.get("features", {}).get("SG_smoothed", {})
        return f"Stratified 5-fold LDA on the SG-smoothed representation achieved accuracy {_number(result.get('accuracy'))} and macro-F1 {_number(result.get('macro_f1'))}. This score is a within-dataset estimate; class repetitions were not associated with a verified independent batch ID."
    if project == "P6":
        return f"The audit counted values below -1000 in {metrics.get('recordings_with_any_value_below_minus_1000')}/{metrics.get('source_recordings_total')} recordings and exact -5000 values in {metrics.get('recordings_with_exact_minus5000')}/{metrics.get('source_recordings_total')}. These different conditions are not treated as interchangeable; the per-record quality table preserves counts and run lengths."
    if project == "P7":
        sg = metrics.get("metrics_by_filter", {}).get("SG21_2", {})
        return f"Leave-one-concentration-mixture-out SG(21,2) evaluation yielded NH3 R² {_number(sg.get('NH3_Gas_A', {}).get('R2'))} and H2 R² {_number(sg.get('H2_Gas_B', {}).get('R2'))}. Residual percentiles summarize only 35 held-out mixtures; synthetic noise/drift results use the recorded seed and specified training-scale perturbation."
    if project == "P8":
        fusion = metrics.get("classification", {}).get("fusion", {})
        classes = ", ".join(metrics.get("label_counts", {}).keys())
        return (
            f"The date-matched dataset contains {metrics.get('labeled_object_day_sessions_with_full_modalities')} labeled object-day sessions "
            f"from {metrics.get('distinct_labeled_object_groups')} objects; leave-one-object-out keeps every date from a held-out object outside training. "
            f"Fusion achieved accuracy {_number(fusion.get('accuracy'))} and macro-F1 {_number(fusion.get('macro_f1'))}. "
            f"The source contains the observed categories {classes}, not only the three rubric examples, and class balance is uneven. "
            "This is exploratory evidence from a limited set of objects, not a population-level ripeness-performance claim."
        )
    return "Interpret only measured metrics shown above."


def main() -> int:
    reports = ROOT / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    index = ["# E-Nose Signal Lab — Technical Reports", "", "Reports below are generated from `outputs/P*` metrics and figures after running the full pipeline.", ""]
    repro = [
        "# Reproduction and GUI Guide",
        "",
        "## Python analyses",
        "From the workspace root, activate the existing virtual environment or use its executable:",
        "",
        "```powershell",
        ".\\.venv\\Scripts\\python.exe scripts\\run_all.py",
        ".\\.venv\\Scripts\\python.exe -m pytest python\\tests -q",
        "```",
        "",
        "Use `--project P1` through `--project P8` for a single analysis and `--smoke` for a smaller development run. A project failure is recorded in `outputs/run_all_summary.json` and causes a nonzero exit status.",
        "",
        "## GUI",
        "Run `run_gui.bat` or `.\\.venv\\Scripts\\python.exe python\\gui\\app.py`. The GUI opens local unified samples and exports filtered CSVs; no network access is required.",
        "",
        "## Rust and Windows-native build status",
        "`cargo check --manifest-path rust\\enose-dsp\\Cargo.toml` validates Rust source without linking. The PyO3 build and Rust unit tests require the MSVC linker; this environment reports `link.exe not found`. The cxx-qt application additionally requires Qt 6 developer tools, qmake and a C++ compiler. These build paths are not reported as passing.",
        "",
        "## Interpretation and boundaries",
        "Never interpret the P4 onset counts as labeled ground truth, the P8 object-held-out score as a stable population classifier, or augmented explosives records as independent if source lineage is unavailable. Raw datasets remain unchanged.",
        "",
    ]
    for project, (dataset, folder) in PROJECTS.items():
        metrics_path = ROOT / "outputs" / folder / "metrics.json"
        analysis_path = ROOT / "outputs" / folder / "analysis.md"
        if not metrics_path.is_file():
            print(f"Missing measured metrics: {metrics_path}", file=sys.stderr)
            return 1
        metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        analysis_text = analysis_path.read_text(encoding="utf-8") if analysis_path.is_file() else "See the project metrics JSON."
        limitation_marker = "## Limitations\n"
        if limitation_marker in analysis_text:
            limitation_text = analysis_text.split(limitation_marker, 1)[1].split("\n## Reproduction", 1)[0]
            metrics["limitations"] = [
                line[2:].strip() for line in limitation_text.splitlines() if line.startswith("- ")
            ]
        marker = "## Methods\n"
        methodology = analysis_text.split(marker, 1)[1].split("\n## Measured results", 1)[0].strip() if marker in analysis_text else "See metrics.json."
        target = reports / f"{project}_{dataset}.md"
        target.write_text(_project_report(project, dataset, folder, metrics, methodology), encoding="utf-8")
        index.append(f"- [{project}: {dataset}](./{target.name})")
    (reports / "README.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    (reports / "REPRODUCTION.md").write_text("\n".join(repro), encoding="utf-8")
    print(f"Generated 8 reports and reproduction guide in {reports}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
