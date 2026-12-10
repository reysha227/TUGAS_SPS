from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pytest
from scipy import signal

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))

from enose_sps import dsp

RTOL = 1e-5
ATOL = 1e-8


def test_convolution_modes_match_numpy_and_edges() -> None:
    x = np.array([3.0, -1.0, 4.0, 2.0, 0.5])
    h = np.array([0.25, 0.5, 0.25])
    np.testing.assert_allclose(dsp.convolve(x, h, "full"), np.convolve(x, h, "full"), rtol=RTOL, atol=ATOL)
    np.testing.assert_allclose(dsp.convolve(x, h, "same"), np.convolve(x, h, "same"), rtol=RTOL, atol=ATOL)
    np.testing.assert_allclose(dsp.convolve(x, h, "valid"), np.convolve(x, h, "valid"), rtol=RTOL, atol=ATOL)
    assert dsp.convolve(x, h, "same").shape == x.shape
    with pytest.raises(ValueError):
        dsp.convolve(x[:2], h, "valid")


def test_moving_average_and_gaussian_kernels() -> None:
    x = np.arange(20, dtype=float)
    np.testing.assert_allclose(dsp.moving_average(x, 5), np.convolve(x, np.ones(5) / 5, mode="same"), rtol=RTOL, atol=ATOL)
    np.testing.assert_allclose(dsp.moving_average(x, 5, boundary="odd"), x, rtol=RTOL, atol=ATOL)
    kernel = dsp.gaussian_kernel(2.0)
    assert len(kernel) % 2 == 1
    assert np.sum(kernel) == pytest.approx(1.0)
    np.testing.assert_allclose(dsp.gaussian_smooth(x, 2.0), x, rtol=RTOL, atol=ATOL)


def test_savitzky_golay_coefficients_and_derivatives() -> None:
    rng = np.random.default_rng(42)
    x = rng.normal(size=256)
    ours = dsp.savitzky_golay(x, 11, 2)
    reference = signal.savgol_filter(x, 11, 2, mode="interp")
    np.testing.assert_allclose(ours[5:-5], reference[5:-5], rtol=RTOL, atol=ATOL)
    coordinates = np.arange(40, dtype=float)
    quadratic = 4 - 2 * coordinates + 0.5 * coordinates**2
    smoothed = dsp.savitzky_golay(quadratic, 7, 2)
    np.testing.assert_allclose(smoothed[3:-3], quadratic[3:-3], rtol=RTOL, atol=ATOL)
    assert smoothed[0] == pytest.approx(quadratic[0])
    np.testing.assert_allclose(dsp.savitzky_golay(quadratic, 7, 2, deriv=1)[3:-3], coordinates[3:-3] - 2, rtol=RTOL, atol=ATOL)
    np.testing.assert_allclose(dsp.savitzky_golay(quadratic, 7, 2, deriv=2)[3:-3], 1.0, rtol=RTOL, atol=ATOL)


def test_central_difference_and_correlation() -> None:
    x = np.arange(10, dtype=float) ** 2
    derivative = dsp.central_difference(x, delta=0.5)
    np.testing.assert_allclose(derivative[1:-1], (x[2:] - x[:-2]), rtol=RTOL, atol=ATOL)
    template = np.array([1.0, 2.0, 1.0])
    observed = np.r_[np.zeros(4), template, np.zeros(2)]
    lags, correlation = dsp.cross_correlate(observed, template)
    assert lags[np.argmax(correlation)] == 4
    assert correlation.max() == pytest.approx(np.dot(template, template))
    _, normalized = dsp.cross_correlate(observed, template, normalize=True)
    assert np.max(np.abs(normalized)) <= 1.0 + ATOL


def test_first_order_sensor_model_and_dynamic_compensation() -> None:
    impulse = dsp.first_order_impulse_response(tau=3.0, fs=2.0, length=100)
    assert np.sum(impulse) == pytest.approx(1.0)
    assert impulse[1] / impulse[0] == pytest.approx(np.exp(-1 / 6))
    x = np.array([0.0, 1.0, 2.0, 3.0, 4.0])
    derivative = np.full_like(x, 2.0)
    np.testing.assert_allclose(dsp.compensate_dynamic(x, tau=0.5, fs=2.0, derivative=derivative), x + 1.0, rtol=RTOL, atol=ATOL)


@pytest.mark.parametrize("length", [1, 2, 8, 32, 128])
def test_dft_fft_ifft_and_goertzel(length: int) -> None:
    rng = np.random.default_rng(100 + length)
    x = rng.normal(size=length)
    np.testing.assert_allclose(dsp.dft(x), np.fft.fft(x), rtol=RTOL, atol=ATOL)
    if length & (length - 1) == 0:
        np.testing.assert_allclose(dsp.fft_radix2(x), np.fft.fft(x), rtol=RTOL, atol=ATOL)
        np.testing.assert_allclose(dsp.ifft_radix2(dsp.fft_radix2(x)), x, rtol=RTOL, atol=ATOL)
        for bin_index in {0, length // 2, length // 3}:
            assert dsp.goertzel(x, bin_index) == pytest.approx(np.fft.fft(x)[bin_index], rel=RTOL, abs=ATOL)


def test_fft_zero_padding_and_validation() -> None:
    x = np.arange(7, dtype=float)
    np.testing.assert_allclose(dsp.fft_radix2(x, 8), np.fft.fft(x, n=8), rtol=RTOL, atol=ATOL)
    with pytest.raises(ValueError, match="power of two"):
        dsp.fft_radix2(x, 7)


@pytest.mark.parametrize("name,reference", [
    ("hann", signal.windows.hann(31, sym=True)),
    ("hamming", signal.windows.hamming(31, sym=True)),
    ("blackman", signal.windows.blackman(31, sym=True)),
])
def test_windows_match_scipy(name: str, reference: np.ndarray) -> None:
    np.testing.assert_allclose(dsp.window(name, 31), reference, rtol=RTOL, atol=ATOL)


def test_short_window_and_empty_robust_filters() -> None:
    for name in ("hann", "hamming", "blackman"):
        np.testing.assert_allclose(dsp.window(name, 1), [1.0], rtol=RTOL, atol=ATOL)
    empty = np.array([], dtype=float)
    assert dsp.median_filter(empty, 3).size == 0
    assert dsp.hampel_filter(empty, 3).size == 0


def test_periodogram_and_welch_match_scipy() -> None:
    rng = np.random.default_rng(7)
    x = rng.normal(size=1024)
    f, p = dsp.periodogram(x, fs=20.0, window_name="hann")
    f_ref, p_ref = signal.periodogram(x, fs=20.0, window="hann", detrend="constant", scaling="density")
    np.testing.assert_allclose(f, f_ref, rtol=RTOL, atol=ATOL)
    np.testing.assert_allclose(p, p_ref, rtol=RTOL, atol=ATOL)
    f, p = dsp.welch(x, fs=20.0, nperseg=256, noverlap=128)
    f_ref, p_ref = signal.welch(x, fs=20.0, nperseg=256, noverlap=128, window="hann", detrend="constant", scaling="density")
    np.testing.assert_allclose(f, f_ref, rtol=RTOL, atol=ATOL)
    np.testing.assert_allclose(p, p_ref, rtol=RTOL, atol=ATOL)


def test_stft_frame_locations_and_values() -> None:
    rng = np.random.default_rng(9)
    x = rng.normal(size=512)
    frequencies, times, spectrum = dsp.stft(x, fs=8.0, nperseg=64, noverlap=48, window_name="hann", nfft=64)
    f_ref, t_ref, spectrum_ref = signal.stft(x, fs=8.0, window=dsp.window("hann", 64), nperseg=64, noverlap=48, nfft=64, boundary=None, padded=False, scaling="spectrum")
    np.testing.assert_allclose(frequencies, f_ref, rtol=RTOL, atol=ATOL)
    np.testing.assert_allclose(times, t_ref, rtol=RTOL, atol=ATOL)
    np.testing.assert_allclose(spectrum / np.sum(dsp.window("hann", 64)), spectrum_ref, rtol=RTOL, atol=ATOL)


@pytest.mark.parametrize("kind,cutoff,pass_zero", [
    ("lowpass", 1.0, True),
    ("highpass", 1.0, False),
    ("bandpass", (1.0, 2.0), False),
    ("bandstop", (1.0, 2.0), True),
])
def test_fir_window_design_matches_scipy(kind: str, cutoff: float | tuple[float, float], pass_zero: bool) -> None:
    ours = dsp.fir_design(cutoff, fs=10.0, numtaps=31, kind=kind)
    reference = signal.firwin(31, cutoff, fs=10.0, pass_zero=pass_zero, window="hamming")
    np.testing.assert_allclose(ours, reference, rtol=RTOL, atol=ATOL)


@pytest.mark.parametrize("order", [1, 2, 4, 5])
@pytest.mark.parametrize("kind", ["lowpass", "highpass"])
def test_butterworth_and_filtering_match_scipy(order: int, kind: str) -> None:
    b, a = dsp.butterworth(order, cutoff=0.12, fs=1.0, btype=kind)
    b_ref, a_ref = signal.butter(order, 0.12, fs=1.0, btype=kind, output="ba")
    np.testing.assert_allclose(b, b_ref, rtol=RTOL, atol=ATOL)
    np.testing.assert_allclose(a, a_ref, rtol=RTOL, atol=ATOL)
    x = np.random.default_rng(order).normal(size=1024)
    np.testing.assert_allclose(dsp.lfilter(b, a, x), signal.lfilter(b, a, x), rtol=RTOL, atol=ATOL)
    np.testing.assert_allclose(dsp.filtfilt(b, a, x), signal.filtfilt(b, a, x), rtol=RTOL, atol=ATOL)


def test_iir_steady_state_initial_condition() -> None:
    b, a = dsp.butterworth(3, 0.1, 1.0)
    zi = dsp.lfilter_zi(b, a)
    output = dsp.lfilter(b, a, np.ones(100), zi=zi, return_state=False)
    np.testing.assert_allclose(output, 1.0, rtol=RTOL, atol=ATOL)
    np.testing.assert_allclose(zi, signal.lfilter_zi(b, a), rtol=RTOL, atol=ATOL)


def test_frequency_response_and_group_delay_match_scipy() -> None:
    b, a = dsp.butterworth(4, 0.1, 1.0)
    frequencies, response = dsp.frequency_response(b, a, fs=1.0, worN=256)
    frequencies_ref, response_ref = signal.freqz(b, a, worN=256, fs=1.0)
    np.testing.assert_allclose(frequencies, frequencies_ref, rtol=RTOL, atol=ATOL)
    np.testing.assert_allclose(response, response_ref, rtol=RTOL, atol=ATOL)
    frequencies, delay = dsp.group_delay(b, a, fs=1.0, worN=256)
    frequencies_ref, delay_ref = signal.group_delay((b, a), w=256, fs=1.0)
    np.testing.assert_allclose(frequencies, frequencies_ref, rtol=RTOL, atol=ATOL)
    valid = np.abs(response) >= 10 ** (-150 / 20)
    np.testing.assert_allclose(delay[valid], delay_ref[valid], rtol=RTOL, atol=ATOL)


def test_median_and_hampel_remove_impulse_without_blurring_step() -> None:
    step = np.r_[np.zeros(20), np.ones(20) * 10]
    contaminated = step.copy()
    contaminated[10] = 1000
    median = dsp.median_filter(contaminated, 7)
    hampel = dsp.hampel_filter(contaminated, 9, 3.0)
    assert median[10] == pytest.approx(0.0)
    assert hampel[10] == pytest.approx(0.0)
    assert median[20] == pytest.approx(10.0)
    assert hampel[20] == pytest.approx(10.0)
    np.testing.assert_allclose(dsp.median_filter(step, 7), step, rtol=RTOL, atol=ATOL)


def test_baseline_correction_and_response_features() -> None:
    x = np.array([2.0, 2.0, 4.0, 6.0])
    np.testing.assert_allclose(dsp.baseline_correction(x, "difference", 2), [0, 0, 2, 4])
    np.testing.assert_allclose(dsp.baseline_correction(x, "relative", 2), [0, 0, 1, 2])
    np.testing.assert_allclose(dsp.baseline_correction(x, "fractional", 2), [0, 0, 1, 2])
    with pytest.raises(ZeroDivisionError):
        dsp.baseline_correction(np.array([0.0, 1.0]), "relative", 1)
    features = dsp.response_features(x, axis=np.array([0.0, 1.0, 3.0, 5.0]), baseline_samples=2)
    assert features["baseline"] == pytest.approx(2.0)
    assert features["peak"] == pytest.approx(6.0)
    assert features["peak_axis"] == pytest.approx(5.0)
    assert features["area"] == pytest.approx(18.0)
    assert features["energy"] == pytest.approx(60.0)
