from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from enose_sps import dsp


OUTPUT = ROOT / "outputs" / "dsp"


def convolution_figure() -> None:
    axis = np.arange(240, dtype=float)
    rng = np.random.default_rng(42)
    raw = 4 + 0.015 * axis + 1.2 * (axis >= 110) + 0.25 * np.sin(axis / 4) + rng.normal(0, 0.12, len(axis))
    figure, plot = plt.subplots(figsize=(10, 4.8), constrained_layout=True)
    plot.plot(axis, raw, color="#65727e", linewidth=0.8, alpha=0.65, label="raw")
    plot.plot(axis, dsp.moving_average(raw, 15, boundary="odd"), linewidth=1.6, label="MA 15")
    plot.plot(axis, dsp.gaussian_smooth(raw, sigma=4), linewidth=1.6, label="Gaussian sigma 4")
    plot.plot(axis, dsp.savitzky_golay(raw, 21, 3), linewidth=1.6, label="Savitzky-Golay (21, 3)")
    plot.set(title="Convolution smoothing and edge handling", xlabel="sample", ylabel="sensor response")
    plot.grid(alpha=0.22)
    plot.legend(ncols=2)
    figure.savefig(OUTPUT / "01_convolution_smoothing.png", dpi=150)
    plt.close(figure)


def spectral_figure() -> None:
    sample_count = 60
    sample_axis = np.arange(sample_count)
    raw = np.sin(2 * np.pi * 0.1033 * sample_axis) + 0.00316 * np.sin(2 * np.pi * 0.31 * sample_axis)
    figure, axes = plt.subplots(1, 3, figsize=(13, 4.5), constrained_layout=True)
    axes[0].plot(sample_axis, raw, color="#333f4b", linewidth=1)
    axes[0].set(title="Test signal: N=60", xlabel="sample", ylabel="amplitude")
    for name in ("rect", "hann", "blackman"):
        weights = dsp.window(name, sample_count)
        spectrum = np.abs(dsp.fft_radix2(raw * weights, 1024))[:513]
        db = 20 * np.log10(np.maximum(spectrum / np.max(spectrum), 10 ** (-150 / 20)))
        axes[1].plot(np.arange(len(db)) / 1024, db, label=name)
    axes[1].set(title="Window leakage (zero padding only densifies)", xlabel="cycles/sample", ylabel="dB re peak", ylim=(-100, 4))
    axes[1].legend()
    rng = np.random.default_rng(7)
    psd_axis = np.arange(512)
    noisy = np.sin(2 * np.pi * 0.08 * psd_axis) + rng.normal(0, 0.25, len(psd_axis))
    frequencies, power = dsp.welch(noisy, fs=1.0, nperseg=128, noverlap=64)
    axes[2].semilogy(frequencies, power, color="#008c8c")
    axes[2].set(title="Welch PSD", xlabel="cycles/sample", ylabel="power / Hz")
    for axis in axes:
        axis.grid(alpha=0.22)
    figure.savefig(OUTPUT / "02_spectral_window_psd.png", dpi=150)
    plt.close(figure)


def filter_figure() -> None:
    fs = 1.0
    b, a = dsp.butterworth(4, 0.08, fs, "lowpass")
    fir = dsp.fir_design(0.08, fs, numtaps=41, kind="lowpass")
    frequencies, response_iir = dsp.frequency_response(b, a, fs, worN=512)
    _, response_fir = dsp.frequency_response(fir, [1.0], fs, worN=512)
    _, delay_iir = dsp.group_delay(b, a, fs, worN=512)
    _, delay_fir = dsp.group_delay(fir, [1.0], fs, worN=512)
    db_iir = 20 * np.log10(np.maximum(np.abs(response_iir), 10 ** (-150 / 20)))
    db_fir = 20 * np.log10(np.maximum(np.abs(response_fir), 10 ** (-150 / 20)))
    time = np.arange(300, dtype=float)
    test_signal = np.where(time >= 70, 1.0, 0.0) + 0.2 * np.sin(2 * np.pi * 0.2 * time)
    causal = dsp.lfilter(b, a, test_signal)
    zero_phase = dsp.filtfilt(b, a, test_signal)
    figure, axes = plt.subplots(1, 3, figsize=(13, 4.5), constrained_layout=True)
    axes[0].plot(frequencies, db_fir, label="FIR Hamming, 41 taps")
    axes[0].plot(frequencies, db_iir, label="Butterworth IIR, order 4")
    axes[0].set(title="Magnitude response", xlabel="Hz", ylabel="dB", ylim=(-150, 5))
    axes[0].legend()
    axes[1].plot(frequencies, delay_fir, label="FIR")
    axes[1].plot(frequencies, delay_iir, label="Butterworth IIR")
    axes[1].set(title="Group delay", xlabel="Hz", ylabel="samples", ylim=(0, 35))
    axes[1].legend()
    axes[2].plot(time, test_signal, color="#687681", linewidth=0.7, label="raw")
    axes[2].plot(time, causal, label="lfilter")
    axes[2].plot(time, zero_phase, label="filtfilt")
    axes[2].set(title="Causal vs zero-phase", xlabel="sample", ylabel="response")
    axes[2].legend()
    for axis in axes:
        axis.grid(alpha=0.22)
    figure.savefig(OUTPUT / "03_filter_response_phase.png", dpi=150)
    plt.close(figure)


def robust_filter_figure() -> None:
    axis = np.arange(180, dtype=float)
    raw = 20 + 0.03 * axis + 3 * (axis >= 95)
    raw[48] += 18
    raw[133] -= 20
    median = dsp.median_filter(raw, 7)
    hampel = dsp.hampel_filter(raw, 9, 3)
    baseline = dsp.baseline_correction(raw, "relative", baseline_samples=20)
    features = dsp.response_features(raw, axis=axis, baseline_samples=20, fs=1.0)
    figure, axes = plt.subplots(2, 1, figsize=(10, 7), constrained_layout=True)
    axes[0].plot(axis, raw, color="#687681", linewidth=0.9, label="raw with impulses")
    axes[0].plot(axis, median, linewidth=1.5, label="median k=7")
    axes[0].plot(axis, hampel, linewidth=1.5, label="Hampel k=9, 3 sigma")
    axes[0].set(title="Impulse rejection", xlabel="sample", ylabel="response")
    axes[0].legend(ncols=3)
    axes[1].plot(axis, baseline, color="#008c8c", label="relative baseline correction")
    axes[1].axvline(features["peak_axis"], color="#c64f3d", linestyle="--", label="max |y|")
    axes[1].set(title=f"Features: peak={features['peak']:.2f}, area={features['area']:.1f}, energy={features['energy']:.1f}", xlabel="sample", ylabel="relative response")
    axes[1].legend()
    for plot in axes:
        plot.grid(alpha=0.22)
    figure.savefig(OUTPUT / "04_robust_baseline_features.png", dpi=150)
    plt.close(figure)


def main() -> int:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    convolution_figure()
    spectral_figure()
    filter_figure()
    robust_filter_figure()
    for path in sorted(OUTPUT.glob("*.png")):
        print(f"{path.relative_to(ROOT)} ({path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
