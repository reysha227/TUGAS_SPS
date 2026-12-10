"""Qt Quick front end for the local E-Nose Signal Lab."""

from __future__ import annotations

import argparse
import csv
import importlib
import os
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from PySide6.QtCore import QObject, Property, QTimer, QUrl, Signal, Slot
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QApplication, QFileDialog
from scipy import signal

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))

from enose_sps import dsp

try:
    rust_dsp = importlib.import_module("enose_dsp")
except ImportError:
    rust_dsp = None


class Backend(QObject):
    changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._file_name = ""
        self._status = "Choose a bundled dataset or open a unified CSV."
        self._feature_text = "No signal loaded."
        self._backend_name = "Python (NumPy DSP)"
        self._engine = "Python"
        self._axis_name = "sample"
        self._axis_unit = "sample"
        self._fs_hz: float | None = None
        self._uniform = False
        self._axis = np.array([], dtype=float)
        self._data = np.empty((0, 0), dtype=float)
        self._channels: list[str] = []
        self._selected_channel = 0
        self._filtered = np.array([], dtype=float)
        self._spectrum_frequency = np.array([], dtype=float)
        self._spectrum_raw = np.array([], dtype=float)
        self._spectrum_filtered = np.array([], dtype=float)
        self._response_frequency = np.array([], dtype=float)
        self._response_db = np.array([], dtype=float)
        self._filter_type = "None"
        self._window_size = 11
        self._cutoff_hz = 0.05
        self._order = 4
        self._sigma = 2.0
        self._zero_phase = True
        self._window_name = "hann"
        self._baseline = "none"
        self._available_engines = ["Python"]
        if rust_dsp is not None:
            self._available_engines.append("Rust / PyO3")
        self.openFile(str(ROOT / "sample_data" / "beef.csv"))

    def _emit(self) -> None:
        self.changed.emit()

    @Property(str, notify=changed)
    def status(self) -> str:
        return self._status

    @Property(str, notify=changed)
    def fileName(self) -> str:
        return self._file_name

    @Property(str, notify=changed)
    def featureText(self) -> str:
        return self._feature_text

    @Property(str, notify=changed)
    def backendName(self) -> str:
        return self._backend_name

    @Property("QVariantList", notify=changed)
    def engines(self) -> list[str]:
        return self._available_engines

    @Property("QVariantList", notify=changed)
    def datasets(self) -> list[str]:
        return sorted(path.name for path in (ROOT / "sample_data").glob("*.csv"))

    @Property("QVariantList", notify=changed)
    def channels(self) -> list[str]:
        return self._channels

    @Property(float, notify=changed)
    def fs(self) -> float:
        return float(self._fs_hz or 0.0)

    @Property(str, notify=changed)
    def axisUnit(self) -> str:
        return self._axis_unit

    @Property(str, notify=changed)
    def frequencyUnit(self) -> str:
        if self._fs_hz is not None:
            return "Hz"
        if self._axis_unit == "sample":
            return "cycles/sample"
        if self._axis_unit != "sample" and self._uniform:
            return f"cycles/{self._axis_unit}"
        return "unavailable"

    @Property("QVariantList", notify=changed)
    def timeAxis(self) -> list[float]:
        return self._axis.tolist()

    @Property("QVariantList", notify=changed)
    def rawData(self) -> list[float]:
        if not self._data.size:
            return []
        return self._data[:, self._selected_channel].tolist()

    @Property("QVariantList", notify=changed)
    def filtData(self) -> list[float]:
        return self._filtered.tolist()

    @Property("QVariantList", notify=changed)
    def specF(self) -> list[float]:
        return self._spectrum_frequency.tolist()

    @Property("QVariantList", notify=changed)
    def specX(self) -> list[float]:
        return self._spectrum_raw.tolist()

    @Property("QVariantList", notify=changed)
    def specY(self) -> list[float]:
        return self._spectrum_filtered.tolist()

    @Property("QVariantList", notify=changed)
    def respF(self) -> list[float]:
        return self._response_frequency.tolist()

    @Property("QVariantList", notify=changed)
    def respDb(self) -> list[float]:
        return self._response_db.tolist()

    @Property("QVariantList", notify=changed)
    def filterTypes(self) -> list[str]:
        if not self._uniform:
            return ["None"]
        values = ["None", "Moving average", "Gaussian", "Savitzky-Golay", "Median", "Hampel"]
        if self._axis_unit == "s" and self._fs_hz is not None:
            values.append("Butterworth low-pass")
        return values

    @Property("QVariantList", notify=changed)
    def baselineOptions(self) -> list[str]:
        return ["none", "difference", "relative", "fractional"]

    @Property("QVariantList", notify=changed)
    def windowOptions(self) -> list[str]:
        return ["rect", "hann", "hamming", "blackman"]

    @Property(str, notify=changed)
    def initialFile(self) -> str:
        return str(ROOT / "sample_data" / "beef.csv")

    @Property(str, notify=changed)
    def screenshotPath(self) -> str:
        return str(ROOT / "outputs" / "gui" / "e_nose_signal_lab.png")

    @Slot(str)
    def openFile(self, file_path: str) -> None:
        path = Path(QUrl(file_path).toLocalFile() if file_path.startswith("file:") else file_path)
        try:
            metadata: dict[str, str] = {}
            with path.open("r", encoding="utf-8-sig", newline="") as stream:
                first = stream.readline().strip()
                if first.startswith("#"):
                    for key, value in re.findall(r"([\w]+)=([^;]+)", first.lstrip("# ")):
                        metadata[key.strip()] = value.strip()
            frame = pd.read_csv(path, comment="#")
            if frame.empty or frame.shape[1] < 2:
                raise ValueError("CSV must contain one axis column and at least one signal channel.")
            axis_column = str(frame.columns[0])
            axis = pd.to_numeric(frame.iloc[:, 0], errors="coerce").to_numpy(dtype=float)
            values = frame.iloc[:, 1:].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float)
            if not np.all(np.isfinite(axis)) or not np.all(np.isfinite(values)):
                raise ValueError("CSV contains non-finite or non-numeric axis/signal values.")
            if np.any(np.diff(axis) <= 0):
                raise ValueError("Signal axis must be strictly increasing.")
            self._axis = axis
            self._data = values
            self._channels = [str(column) for column in frame.columns[1:]]
            self._selected_channel = 0
            self._axis_name = axis_column
            self._axis_unit = metadata.get("axis_unit", axis_column.partition("_")[2] or "sample")
            if self._axis_unit == "V":
                self._axis_unit = "V"
            self._uniform = len(axis) < 3 or bool(np.allclose(np.diff(axis), np.diff(axis)[0], rtol=1e-5, atol=1e-10))
            parsed_fs = metadata.get("fs")
            self._fs_hz = float(parsed_fs) if parsed_fs and self._axis_unit in {"s", "min"} else None
            if self._axis_unit == "s" and self._fs_hz is None and self._uniform and len(axis) > 1:
                self._fs_hz = 1.0 / float(np.diff(axis)[0])
            if self._axis_unit not in {"s", "min"}:
                self._fs_hz = None
            self._file_name = path.name
            self._status = f"Loaded {len(axis)} samples × {values.shape[1]} channels; axis={self._axis_unit}."
            self._process_current()
        except (OSError, ValueError, UnicodeError, pd.errors.ParserError) as error:
            self._status = f"Load failed: {error}"
            self._emit()

    @Slot(str)
    def openSample(self, file_name: str) -> None:
        path = (ROOT / "sample_data" / Path(file_name).name).resolve()
        sample_root = (ROOT / "sample_data").resolve()
        if path.parent != sample_root or not path.is_file():
            self._status = f"Unknown bundled sample: {file_name}"
            self._emit()
            return
        self.openFile(str(path))

    @Slot()
    def chooseFile(self) -> None:
        path, _ = QFileDialog.getOpenFileName(None, "Open unified E-Nose CSV", str(ROOT / "sample_data"), "CSV files (*.csv)")
        if path:
            self.openFile(path)

    @Slot()
    def exportCsv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(None, "Export filtered signal", str(ROOT / "outputs" / "gui" / "filtered.csv"), "CSV files (*.csv)")
        if path:
            self.saveCsv(path)

    @Slot(int)
    def setChannel(self, index: int) -> None:
        if not 0 <= index < len(self._channels):
            self._status = f"Invalid channel index: {index}"
            self._emit()
            return
        self._selected_channel = index
        self._process_current()

    @Slot(str)
    def setEngine(self, engine: str) -> None:
        if engine not in self._available_engines:
            self._status = f"Requested engine is unavailable: {engine}"
            self._emit()
            return
        self._engine = engine
        self._backend_name = "Python (NumPy DSP)" if engine == "Python" else "Rust (PyO3 filter/FFT; Python feature summary)"
        self._process_current()

    @Slot(str, int, float, int, float, bool, str, str)
    def process(
        self,
        filter_type: str,
        window_size: int,
        cutoff_hz: float,
        order: int,
        sigma: float,
        zero_phase: bool,
        window_name: str,
        baseline: str,
    ) -> None:
        self._filter_type = filter_type
        self._window_size = max(1, int(window_size))
        if self._window_size % 2 == 0:
            self._window_size += 1
        self._cutoff_hz = float(cutoff_hz)
        self._order = max(1, int(order))
        self._sigma = max(float(sigma), 1e-6)
        self._zero_phase = bool(zero_phase)
        self._window_name = window_name
        self._baseline = baseline
        self._process_current()

    def _process_current(self) -> None:
        if not self._data.size:
            self._filtered = np.array([], dtype=float)
            self._emit()
            return
        if not self._uniform and self._filter_type != "None":
            self._status = "Filtering disabled: input timestamps are non-uniform; no resampling across gaps is performed."
            self._filtered = self._data[:, self._selected_channel].copy()
            self._clear_spectral_response()
            self._emit()
            return
        source = self._data[:, self._selected_channel]
        try:
            baseline_corrected = dsp.baseline_correction(source, self._baseline)
            output = self._apply_filter(baseline_corrected)
            self._filtered = output
            self._update_frequency_data(source, output)
            self._update_response()
            features = dsp.response_features(output, axis=self._axis, fs=self._fs_hz)
            self._feature_text = "\n".join(f"{key}: {value:.6g}" for key, value in features.items())
            self._status = f"Processed {self._file_name} · {self._channels[self._selected_channel]} · {self._backend_name}"
        except (ValueError, ZeroDivisionError, FloatingPointError, ImportError) as error:
            self._filtered = source.copy()
            self._clear_spectral_response()
            self._status = f"Processing failed: {error}"
            self._feature_text = "Features unavailable until processing succeeds."
        self._emit()

    def _apply_filter(self, source: np.ndarray) -> np.ndarray:
        window = min(self._window_size, len(source) if len(source) % 2 else max(1, len(source) - 1))
        if window % 2 == 0:
            window -= 1
        if self._engine == "Rust / PyO3":
            if rust_dsp is None:
                raise ImportError("Rust PyO3 extension was not built.")
            if self._filter_type == "None":
                return source.copy()
            if self._filter_type == "Moving average":
                return np.asarray(rust_dsp.moving_average(source.tolist(), window), dtype=float)
            if self._filter_type == "Median":
                return np.asarray(rust_dsp.median_filter(source.tolist(), window), dtype=float)
            if self._filter_type == "Hampel":
                return np.asarray(rust_dsp.hampel_filter(source.tolist(), window, 3.0), dtype=float)
            raise ValueError(f"{self._filter_type} is not implemented by the Rust engine; Python fallback is intentionally disabled.")
        if self._filter_type == "None":
            return source.copy()
        if self._filter_type == "Moving average":
            return dsp.moving_average(source, window, boundary="reflect")
        if self._filter_type == "Gaussian":
            return dsp.gaussian_smooth(source, self._sigma)
        if self._filter_type == "Savitzky-Golay":
            return dsp.savitzky_golay(source, window, min(2, window - 1))
        if self._filter_type == "Median":
            return dsp.median_filter(source, window)
        if self._filter_type == "Hampel":
            return dsp.hampel_filter(source, window, 3.0)
        if self._filter_type == "Butterworth low-pass":
            if self._fs_hz is None:
                raise ValueError("Butterworth requires a time axis with a verified sampling rate.")
            b, a = dsp.butterworth(self._order, self._cutoff_hz, self._fs_hz)
            return dsp.filtfilt(b, a, source) if self._zero_phase else dsp.lfilter(b, a, source)
        raise ValueError(f"Unknown filter: {self._filter_type}")

    def _update_frequency_data(self, source: np.ndarray, output: np.ndarray) -> None:
        self._spectrum_frequency = np.array([], dtype=float)
        self._spectrum_raw = np.array([], dtype=float)
        self._spectrum_filtered = np.array([], dtype=float)
        if not self._uniform or len(source) < 2:
            return
        if self._axis_unit in {"s", "min"}:
            step = 1.0 / float(self._fs_hz) if self._fs_hz else float(np.diff(self._axis)[0])
            scale = 1.0 / step
        else:
            scale = 1.0 / float(np.diff(self._axis)[0]) if len(self._axis) > 1 else 1.0
        window = dsp.window(self._window_name, len(source))
        if self._engine == "Rust / PyO3" and rust_dsp is not None:
            n_fft = 1 << (len(source) - 1).bit_length()
            raw_input = np.pad(source * window, (0, n_fft - len(source)))
            filtered_input = np.pad(output * window, (0, n_fft - len(output)))
            real_raw, imag_raw = rust_dsp.fft(raw_input.tolist())
            real_filtered, imag_filtered = rust_dsp.fft(filtered_input.tolist())
            self._spectrum_frequency = np.fft.rfftfreq(n_fft, d=1.0 / scale)
            self._spectrum_raw = np.hypot(real_raw, imag_raw)[:len(self._spectrum_frequency)]
            self._spectrum_filtered = np.hypot(real_filtered, imag_filtered)[:len(self._spectrum_frequency)]
        else:
            self._spectrum_frequency = np.fft.rfftfreq(len(source), d=1.0 / scale)
            self._spectrum_raw = np.abs(np.fft.rfft(source * window))
            self._spectrum_filtered = np.abs(np.fft.rfft(output * window))

    def _update_response(self) -> None:
        self._response_frequency = np.array([], dtype=float)
        self._response_db = np.array([], dtype=float)
        if self._filter_type in {"None", "Median", "Hampel"} or not self._uniform:
            return
        if self._filter_type == "Butterworth low-pass":
            if self._fs_hz is None:
                return
            b, a = dsp.butterworth(self._order, self._cutoff_hz, self._fs_hz)
            frequency, response = dsp.frequency_response(b, a, fs=self._fs_hz)
        else:
            if self._filter_type == "Moving average":
                coefficients = np.full(self._window_size, 1.0 / self._window_size)
            elif self._filter_type == "Gaussian":
                coefficients = dsp.gaussian_kernel(self._sigma)
            else:
                coefficients = dsp.savitzky_golay_coefficients(self._window_size, min(2, self._window_size - 1))
            frequency, response = signal.freqz(coefficients, worN=512)
            frequency = frequency / (2 * np.pi) * (self._fs_hz or (1.0 / np.diff(self._axis)[0]))
        magnitude_db = 20 * np.log10(np.maximum(np.abs(response), 1e-12))
        self._response_frequency = np.asarray(frequency, dtype=float)
        self._response_db = np.asarray(magnitude_db, dtype=float)

    def _clear_spectral_response(self) -> None:
        self._spectrum_frequency = np.array([], dtype=float)
        self._spectrum_raw = np.array([], dtype=float)
        self._spectrum_filtered = np.array([], dtype=float)
        self._response_frequency = np.array([], dtype=float)
        self._response_db = np.array([], dtype=float)

    @Slot(str)
    def saveCsv(self, file_path: str) -> None:
        path = Path(QUrl(file_path).toLocalFile() if file_path.startswith("file:") else file_path)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            if self._engine == "Rust / PyO3":
                if rust_dsp is None:
                    raise ImportError("Rust PyO3 extension was not built.")
                rust_dsp.save_csv(str(path), self._axis.tolist(), self.rawData, self._filtered.tolist())
            else:
                with path.open("w", encoding="utf-8", newline="") as stream:
                    writer = csv.writer(stream)
                    writer.writerow([self._axis_name, "raw", "filtered"])
                    writer.writerows(zip(self._axis.tolist(), self.rawData, self._filtered.tolist()))
            self._status = f"Exported filtered signal: {path}"
        except (OSError, ValueError, ImportError) as error:
            self._status = f"Export failed: {error}"
        self._emit()

    @Slot(result=str)
    def outputPath(self) -> str:
        return self.screenshotPath

    @Slot()
    def processDefaults(self) -> None:
        self.process(
            self._filter_type,
            self._window_size,
            self._cutoff_hz,
            self._order,
            self._sigma,
            self._zero_phase,
            self._window_name,
            self._baseline,
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screenshot", nargs="?", const="", help="render the actual QML window to PNG and exit")
    parser.add_argument("--smoke", action="store_true", help="load QML offscreen and exit after checking initial data")
    args = parser.parse_args()
    if os.name == "nt" and not os.environ.get("QT_QPA_FONTDIR"):
        windows_fonts = Path(os.environ.get("WINDIR", "C:\\Windows")) / "Fonts"
        if windows_fonts.is_dir():
            os.environ["QT_QPA_FONTDIR"] = str(windows_fonts)
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    QQuickStyle.setStyle("Basic")
    app = QApplication(sys.argv[:1])
    engine = QQmlApplicationEngine()
    backend = Backend()
    engine.rootContext().setContextProperty("backend", backend)

    def report_qml_warnings(warnings: list[Any]) -> None:
        for warning in warnings:
            print(warning.toString(), file=sys.stderr)

    engine.warnings.connect(report_qml_warnings)
    qml_path = ROOT / "qml" / "Main.qml"
    engine.load(QUrl.fromLocalFile(str(qml_path)))
    if not engine.rootObjects():
        return 2
    window = engine.rootObjects()[0]
    window.show()
    if args.smoke:
        QTimer.singleShot(800, app.quit)
        return app.exec()
    if args.screenshot is not None:
        output = Path(args.screenshot) if args.screenshot else Path(backend.screenshotPath)

        def capture() -> None:
            output.parent.mkdir(parents=True, exist_ok=True)
            screen = app.primaryScreen()
            if screen is None:
                backend._status = "Screenshot failed: Qt has no primary screen."
            else:
                image = screen.grabWindow(window.winId())
                if image.isNull() or not image.save(str(output)):
                    backend._status = f"Screenshot failed: Qt did not return a rendered image for {output}"
                else:
                    backend._status = f"Screenshot saved: {output}"
            app.quit()

        QTimer.singleShot(1600, capture)
        return app.exec()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
