"""Direct NumPy implementations of the SPS convolution, spectral and filter algorithms."""

from __future__ import annotations

from math import factorial, pi
from typing import Literal

import numpy as np

Array = np.ndarray
Mode = Literal["full", "same", "valid"]


def _vector(values: Array, name: str = "signal") -> Array:
    result = np.asarray(values)
    if result.ndim != 1:
        raise ValueError(f"{name} must be one-dimensional")
    return result


def _real_vector(values: Array, name: str = "signal") -> Array:
    result = np.asarray(values, dtype=float)
    if result.ndim != 1:
        raise ValueError(f"{name} must be one-dimensional")
    if not np.all(np.isfinite(result)):
        raise ValueError(f"{name} must contain only finite values")
    return result


def _odd_pad(values: Array, left: int, right: int) -> Array:
    x = _real_vector(values)
    if not len(x):
        return x.copy()
    if len(x) == 1:
        return np.pad(x, (left, right), mode="edge")
    padded = np.pad(x, (left, right), mode="reflect")
    if left:
        padded[:left] = 2 * x[0] - padded[:left]
    if right:
        padded[-right:] = 2 * x[-1] - padded[-right:]
    return padded


def convolve(x: Array, h: Array, mode: Mode = "full") -> Array:
    """Linear convolution by shift-and-add, with NumPy-compatible `same` centering."""
    signal = _vector(x, "x")
    kernel = _vector(h, "h")
    if mode not in {"full", "same", "valid"}:
        raise ValueError("mode must be 'full', 'same', or 'valid'")
    if not len(signal) or not len(kernel):
        return np.asarray([], dtype=np.result_type(signal, kernel, float))
    if mode == "valid" and len(signal) < len(kernel):
        raise ValueError("valid mode requires len(x) >= len(h)")
    full = np.zeros(len(signal) + len(kernel) - 1, dtype=np.result_type(signal, kernel, float))
    for index, coefficient in enumerate(kernel):
        full[index:index + len(signal)] += coefficient * signal
    if mode == "full":
        return full
    if mode == "same":
        start = (len(kernel) - 1) // 2
        return full[start:start + len(signal)]
    return full[len(kernel) - 1:len(signal)]


def _same_boundary(x: Array, h: Array, boundary: str) -> Array:
    if boundary == "zero":
        return convolve(x, h, "same")
    left = (len(h) - 1) // 2
    right = len(h) - 1 - left
    if boundary == "odd":
        padded = _odd_pad(x, left, right)
    elif boundary == "reflect":
        padded = np.pad(_real_vector(x), (left, right), mode="symmetric")
    else:
        raise ValueError("boundary must be 'zero', 'reflect', or 'odd'")
    return convolve(padded, h, "valid")


def moving_average(x: Array, window_size: int, mode: Mode = "same", boundary: str = "zero") -> Array:
    if window_size < 1:
        raise ValueError("window_size must be positive")
    kernel = np.full(window_size, 1.0 / window_size)
    if mode == "same" and boundary != "zero":
        return _same_boundary(x, kernel, boundary)
    return convolve(x, kernel, mode)


def gaussian_kernel(sigma: float, radius: int | None = None, truncate: float = 4.0) -> Array:
    if not np.isfinite(sigma) or sigma <= 0:
        raise ValueError("sigma must be positive and finite")
    if radius is None:
        radius = max(1, int(np.ceil(truncate * sigma)))
    if radius < 0:
        raise ValueError("radius must be non-negative")
    offsets = np.arange(-radius, radius + 1, dtype=float)
    kernel = np.exp(-0.5 * (offsets / sigma) ** 2)
    return kernel / np.sum(kernel)


def gaussian_smooth(x: Array, sigma: float, radius: int | None = None, boundary: str = "odd") -> Array:
    kernel = gaussian_kernel(sigma, radius)
    if boundary == "zero":
        return convolve(x, kernel, "same")
    return _same_boundary(x, kernel, boundary)


def savitzky_golay_coefficients(window_length: int, polyorder: int, deriv: int = 0, delta: float = 1.0) -> Array:
    if window_length < 1 or window_length % 2 == 0:
        raise ValueError("window_length must be a positive odd integer")
    if polyorder < 0 or polyorder >= window_length:
        raise ValueError("polyorder must be in [0, window_length)")
    if deriv < 0 or deriv > polyorder:
        raise ValueError("deriv must be in [0, polyorder]")
    if not np.isfinite(delta) or delta <= 0:
        raise ValueError("delta must be positive and finite")
    half = window_length // 2
    offsets = np.arange(-half, half + 1, dtype=float)
    design = np.vander(offsets, N=polyorder + 1, increasing=True)
    pseudo_inverse = np.linalg.pinv(design)
    return factorial(deriv) * pseudo_inverse[deriv] / delta**deriv


def savitzky_golay(x: Array, window_length: int, polyorder: int, deriv: int = 0, delta: float = 1.0, boundary: str = "odd") -> Array:
    signal = _real_vector(x)
    if window_length > len(signal):
        raise ValueError("window_length cannot exceed signal length")
    coefficients = savitzky_golay_coefficients(window_length, polyorder, deriv, delta)
    if boundary == "zero":
        return convolve(signal, coefficients[::-1], "same")
    if boundary == "odd":
        padded = _odd_pad(signal, window_length // 2, window_length // 2)
    elif boundary == "reflect":
        padded = np.pad(signal, window_length // 2, mode="symmetric")
    else:
        raise ValueError("boundary must be 'zero', 'reflect', or 'odd'")
    return convolve(padded, coefficients[::-1], "valid")


def central_difference(x: Array, delta: float = 1.0) -> Array:
    signal = _real_vector(x)
    if delta <= 0 or not np.isfinite(delta):
        raise ValueError("delta must be positive and finite")
    derivative = np.zeros_like(signal)
    if len(signal) == 2:
        derivative[:] = (signal[1] - signal[0]) / delta
    elif len(signal) > 2:
        derivative[0] = (signal[1] - signal[0]) / delta
        derivative[-1] = (signal[-1] - signal[-2]) / delta
        derivative[1:-1] = (signal[2:] - signal[:-2]) / (2 * delta)
    return derivative


def cross_correlate(x: Array, y: Array, normalize: bool = False) -> tuple[Array, Array]:
    signal = _real_vector(x, "x")
    template = _real_vector(y, "y")
    if not len(signal) or not len(template):
        raise ValueError("x and y must be non-empty")
    correlation = np.zeros(len(signal) + len(template) - 1)
    lags = np.arange(-(len(template) - 1), len(signal))
    for index, lag in enumerate(lags):
        x_start = max(0, lag)
        x_end = min(len(signal), lag + len(template))
        y_start = x_start - lag
        y_end = x_end - lag
        correlation[index] = np.dot(signal[x_start:x_end], template[y_start:y_end])
    if normalize:
        scale = np.linalg.norm(signal) * np.linalg.norm(template)
        if scale > 0:
            correlation /= scale
        else:
            correlation[:] = 0
    return lags, correlation


def dft(x: Array, n: int | None = None) -> Array:
    signal = _vector(x, "x").astype(complex, copy=False)
    if n is None:
        n = len(signal)
    if n < 1:
        raise ValueError("n must be positive")
    work = np.zeros(n, dtype=complex)
    work[:min(n, len(signal))] = signal[:n]
    indices = np.arange(n)
    twiddle = np.exp(-2j * pi * np.outer(indices, indices) / n)
    return twiddle @ work


def _is_power_of_two(n: int) -> bool:
    return n > 0 and n & (n - 1) == 0


def fft_radix2(x: Array, n: int | None = None) -> Array:
    signal = _vector(x, "x").astype(complex, copy=False)
    if n is None:
        n = len(signal)
    if not _is_power_of_two(n):
        raise ValueError("FFT length must be a power of two")
    if n < len(signal):
        raise ValueError("FFT length cannot be shorter than the input")
    data = np.zeros(n, dtype=complex)
    data[:len(signal)] = signal
    bits = n.bit_length() - 1
    for index in range(n):
        reversed_index = int(f"{index:0{bits}b}"[::-1], 2) if bits else 0
        if reversed_index > index:
            data[index], data[reversed_index] = data[reversed_index], data[index]
    size = 2
    while size <= n:
        half = size // 2
        root_step = np.exp(-2j * pi / size)
        for start in range(0, n, size):
            root = 1 + 0j
            for offset in range(half):
                top = data[start + offset]
                bottom = root * data[start + offset + half]
                data[start + offset] = top + bottom
                data[start + offset + half] = top - bottom
                root *= root_step
        size *= 2
    return data


def ifft_radix2(x: Array, n: int | None = None) -> Array:
    signal = _vector(x, "x").astype(complex, copy=False)
    if n is None:
        n = len(signal)
    if n < len(signal):
        raise ValueError("IFFT length cannot be shorter than the input")
    return np.conjugate(fft_radix2(np.conjugate(signal), n)) / n


def goertzel(x: Array, k: int) -> complex:
    signal = _vector(x, "x").astype(complex, copy=False)
    n = len(signal)
    if n < 1 or not 0 <= k < n:
        raise ValueError("k must be a DFT bin for a non-empty input")
    coefficient = 2 * np.cos(2 * pi * k / n)
    previous = 0j
    previous2 = 0j
    for sample in signal:
        current = sample + coefficient * previous - previous2
        previous2, previous = previous, current
    current = coefficient * previous - previous2
    previous2, previous = previous, current
    return previous - np.exp(-2j * pi * k / n) * previous2


def window(name: str, length: int, periodic: bool = False) -> Array:
    if length < 0:
        raise ValueError("length must be non-negative")
    if length == 0:
        return np.empty(0, dtype=float)
    key = name.lower()
    if key in {"rect", "rectangular", "boxcar"}:
        return np.ones(length)
    if key not in {"hann", "hamming", "blackman"}:
        raise ValueError("window must be rect, hann, hamming, or blackman")
    if length == 1:
        return np.ones(1)
    denominator = length if periodic else max(1, length - 1)
    phase = 2 * pi * np.arange(length) / denominator
    if key == "hann":
        return 0.5 - 0.5 * np.cos(phase)
    if key == "hamming":
        return 0.54 - 0.46 * np.cos(phase)
    return 0.42 - 0.5 * np.cos(phase) + 0.08 * np.cos(2 * phase)


def frequency_axis(length: int, fs: float, one_sided: bool = False) -> Array:
    if length < 1 or fs <= 0 or not np.isfinite(fs):
        raise ValueError("length and fs must be positive")
    if one_sided:
        return np.arange(length // 2 + 1, dtype=float) * fs / length
    return np.fft.fftfreq(length, d=1 / fs)


def _transform(x: Array, n: int) -> Array:
    if _is_power_of_two(n):
        return fft_radix2(x, n)
    return dft(x, n)


def periodogram(x: Array, fs: float = 1.0, window_name: str = "hann", nfft: int | None = None, detrend: bool = True) -> tuple[Array, Array]:
    signal = _real_vector(x)
    if not len(signal) or fs <= 0 or not np.isfinite(fs):
        raise ValueError("signal must be non-empty and fs must be positive")
    length = len(signal)
    if nfft is None:
        nfft = length
    if nfft < length:
        raise ValueError("nfft must be at least the signal length")
    data = signal - np.mean(signal) if detrend else signal.copy()
    weights = window(window_name, length, periodic=True)
    spectrum = _transform(data * weights, nfft)
    power = np.abs(spectrum[:nfft // 2 + 1]) ** 2 / (fs * np.sum(weights**2))
    if nfft % 2 == 0:
        power[1:-1] *= 2
    else:
        power[1:] *= 2
    return frequency_axis(nfft, fs, one_sided=True), power


def welch(x: Array, fs: float = 1.0, nperseg: int = 256, noverlap: int | None = None, window_name: str = "hann", nfft: int | None = None, detrend: bool = True) -> tuple[Array, Array]:
    signal = _real_vector(x)
    if not len(signal):
        raise ValueError("signal must be non-empty")
    if nperseg < 1:
        raise ValueError("nperseg must be positive")
    nperseg = min(nperseg, len(signal))
    if noverlap is None:
        noverlap = nperseg // 2
    if not 0 <= noverlap < nperseg:
        raise ValueError("noverlap must be in [0, nperseg)")
    if nfft is None:
        nfft = nperseg
    if nfft < nperseg:
        raise ValueError("nfft must be at least nperseg")
    step = nperseg - noverlap
    starts = range(0, len(signal) - nperseg + 1, step)
    weights = window(window_name, nperseg, periodic=True)
    scale = fs * np.sum(weights**2)
    accumulated = np.zeros(nfft // 2 + 1)
    segment_count = 0
    for start in starts:
        segment = signal[start:start + nperseg]
        if detrend:
            segment = segment - np.mean(segment)
        spectrum = _transform(segment * weights, nfft)
        power = np.abs(spectrum[:nfft // 2 + 1]) ** 2 / scale
        if nfft % 2 == 0:
            power[1:-1] *= 2
        else:
            power[1:] *= 2
        accumulated += power
        segment_count += 1
    if not segment_count:
        raise ValueError("no complete segments available")
    return frequency_axis(nfft, fs, one_sided=True), accumulated / segment_count


def stft(x: Array, fs: float = 1.0, nperseg: int = 128, noverlap: int | None = None, window_name: str = "hann", nfft: int | None = None) -> tuple[Array, Array, Array]:
    signal = _real_vector(x)
    if not len(signal) or fs <= 0 or not np.isfinite(fs):
        raise ValueError("signal must be non-empty and fs must be positive")
    if nperseg < 1 or nperseg > len(signal):
        raise ValueError("nperseg must be between 1 and signal length")
    if noverlap is None:
        noverlap = nperseg // 2
    if not 0 <= noverlap < nperseg:
        raise ValueError("noverlap must be in [0, nperseg)")
    if nfft is None:
        nfft = 1 << (nperseg - 1).bit_length()
    if nfft < nperseg:
        raise ValueError("nfft must be at least nperseg")
    weights = window(window_name, nperseg)
    step = nperseg - noverlap
    starts = range(0, len(signal) - nperseg + 1, step)
    frames = [_transform(signal[start:start + nperseg] * weights, nfft)[:nfft // 2 + 1] for start in starts]
    spectrum = np.asarray(frames, dtype=complex).T
    frequencies = frequency_axis(nfft, fs, one_sided=True)
    times = (np.arange(spectrum.shape[1]) * step + nperseg / 2) / fs
    return frequencies, times, spectrum


def first_order_impulse_response(tau: float, fs: float, length: int) -> Array:
    if tau <= 0 or fs <= 0 or length < 1:
        raise ValueError("tau, fs, and length must be positive")
    indices = np.arange(length, dtype=float)
    response = np.exp(-indices / (fs * tau))
    return response / np.sum(response)


def compensate_dynamic(x: Array, tau: float, fs: float, derivative: Array | None = None) -> Array:
    signal = _real_vector(x)
    if tau < 0 or fs <= 0:
        raise ValueError("tau must be non-negative and fs positive")
    slope = central_difference(signal, 1 / fs) if derivative is None else _real_vector(derivative, "derivative")
    if len(slope) != len(signal):
        raise ValueError("derivative and signal must have equal lengths")
    return signal + tau * slope


def _poly_from_roots(roots: list[complex]) -> Array:
    coefficients = np.array([1.0 + 0.0j])
    for root in roots:
        product = np.zeros(len(coefficients) + 1, dtype=complex)
        product[:-1] += coefficients
        product[1:] -= root * coefficients
        coefficients = product
    return coefficients


def fir_design(cutoff: float | tuple[float, float], fs: float, numtaps: int = 31, kind: str = "lowpass", window_name: str = "hamming") -> Array:
    if fs <= 0 or numtaps < 3 or numtaps % 2 == 0:
        raise ValueError("fs must be positive and numtaps must be an odd integer >= 3")
    center = (numtaps - 1) // 2
    offsets = np.arange(numtaps, dtype=float) - center
    key = kind.lower().replace("-", "").replace("_", "")
    weights = window(window_name, numtaps)

    def lowpass(fc: float) -> Array:
        if not 0 < fc < fs / 2:
            raise ValueError("cutoff must lie strictly between zero and Nyquist")
        return (2 * fc / fs) * np.sinc(2 * fc * offsets / fs) * weights

    if key in {"low", "lowpass", "lp"}:
        taps = lowpass(float(cutoff))
    elif key in {"high", "highpass", "hp"}:
        taps = -lowpass(float(cutoff))
        taps[center] += 1
    elif key in {"bandpass", "bp"}:
        if not isinstance(cutoff, tuple) or len(cutoff) != 2 or cutoff[0] >= cutoff[1]:
            raise ValueError("bandpass cutoff must be an increasing (low, high) pair")
        taps = lowpass(cutoff[1]) - lowpass(cutoff[0])
    elif key in {"bandstop", "stop", "bs"}:
        if not isinstance(cutoff, tuple) or len(cutoff) != 2 or cutoff[0] >= cutoff[1]:
            raise ValueError("bandstop cutoff must be an increasing (low, high) pair")
        taps = lowpass(cutoff[0]) + (np.eye(1, numtaps, center).ravel() - lowpass(cutoff[1]))
    else:
        raise ValueError("kind must be lowpass, highpass, bandpass, or bandstop")
    omega = 0 if key in {"low", "lowpass", "lp", "bandstop", "stop", "bs"} else pi if key in {"high", "highpass", "hp"} else pi * sum(cutoff) / fs
    response = np.sum(taps * np.exp(-1j * omega * np.arange(numtaps)))
    if abs(response) == 0:
        raise ValueError("filter normalization response is zero")
    return taps / abs(response)


def butterworth(order: int, cutoff: float, fs: float, btype: str = "lowpass") -> tuple[Array, Array]:
    if order < 1 or fs <= 0 or not np.isfinite(fs):
        raise ValueError("order and fs must be positive")
    if not 0 < cutoff < fs / 2:
        raise ValueError("cutoff must lie strictly between zero and Nyquist")
    key = btype.lower().replace("-", "").replace("_", "")
    if key not in {"low", "lowpass", "high", "highpass"}:
        raise ValueError("btype must be lowpass or highpass")
    normalized_poles = [np.exp(1j * pi * (2 * index + order - 1) / (2 * order)) for index in range(1, order + 1)]
    warped_cutoff = 2 * fs * np.tan(pi * cutoff / fs)
    if key in {"low", "lowpass"}:
        analog_poles = [warped_cutoff * pole for pole in normalized_poles]
        digital_zeros = [-1.0 + 0j] * order
        normalize_at = 0.0
    else:
        analog_poles = [warped_cutoff / pole for pole in normalized_poles]
        digital_zeros = [1.0 + 0j] * order
        normalize_at = pi
    digital_poles = [(2 * fs + pole) / (2 * fs - pole) for pole in analog_poles]
    numerator = _poly_from_roots(digital_zeros).real
    denominator = _poly_from_roots(digital_poles).real
    points = np.exp(-1j * normalize_at * np.arange(order + 1))
    gain = abs(np.dot(denominator, points)) / abs(np.dot(numerator, points))
    numerator *= gain
    return numerator, denominator


def _normalized_coefficients(b: Array, a: Array) -> tuple[Array, Array]:
    numerator = _real_vector(b, "b")
    denominator = _real_vector(a, "a")
    if not len(numerator) or not len(denominator) or denominator[0] == 0:
        raise ValueError("b and a must be non-empty and a[0] non-zero")
    return numerator / denominator[0], denominator / denominator[0]


def frequency_response(b: Array, a: Array, fs: float = 1.0, worN: int = 512) -> tuple[Array, Array]:
    numerator, denominator = _normalized_coefficients(b, a)
    if fs <= 0 or worN < 2:
        raise ValueError("fs must be positive and worN must be at least 2")
    frequencies = np.arange(worN, dtype=float) * fs / (2 * worN)
    omega = 2 * pi * frequencies / fs
    powers_b = np.exp(-1j * np.outer(omega, np.arange(len(numerator))))
    powers_a = np.exp(-1j * np.outer(omega, np.arange(len(denominator))))
    response = (powers_b @ numerator) / (powers_a @ denominator)
    return frequencies, response


def group_delay(b: Array, a: Array, fs: float = 1.0, worN: int = 512, epsilon: float = 1e-14) -> tuple[Array, Array]:
    numerator, denominator = _normalized_coefficients(b, a)
    if fs <= 0 or worN < 2:
        raise ValueError("fs must be positive and worN must be at least 2")
    frequencies = np.arange(worN, dtype=float) * fs / (2 * worN)
    omega = 2 * pi * frequencies / fs
    b_index = np.arange(len(numerator))
    a_index = np.arange(len(denominator))
    b_terms = np.exp(-1j * np.outer(omega, b_index))
    a_terms = np.exp(-1j * np.outer(omega, a_index))
    response_b = b_terms @ numerator
    response_a = a_terms @ denominator
    derivative_b = b_terms @ (-1j * b_index * numerator)
    derivative_a = a_terms @ (-1j * a_index * denominator)
    logarithmic_derivative = derivative_b / response_b - derivative_a / response_a
    delay = -np.imag(logarithmic_derivative)
    magnitude = np.abs(response_b / response_a)
    response_floor = 10 ** (-150 / 20)
    delay[(np.abs(response_b) <= epsilon) | (np.abs(response_a) <= epsilon) | (magnitude < response_floor)] = np.nan
    return frequencies, delay


def lfilter_zi(b: Array, a: Array) -> Array:
    numerator, denominator = _normalized_coefficients(b, a)
    length = max(len(numerator), len(denominator))
    numerator = np.pad(numerator, (0, length - len(numerator)))
    denominator = np.pad(denominator, (0, length - len(denominator)))
    if length == 1:
        return np.empty(0, dtype=float)
    steady_output = np.sum(numerator) / np.sum(denominator)
    increments = numerator[1:] - steady_output * denominator[1:]
    return np.cumsum(increments[::-1])[::-1]


def lfilter(b: Array, a: Array, x: Array, zi: Array | None = None, return_state: bool = False) -> Array | tuple[Array, Array]:
    numerator, denominator = _normalized_coefficients(b, a)
    signal = _real_vector(x)
    length = max(len(numerator), len(denominator))
    numerator = np.pad(numerator, (0, length - len(numerator)))
    denominator = np.pad(denominator, (0, length - len(denominator)))
    state_size = length - 1
    state = np.zeros(state_size) if zi is None else np.asarray(zi, dtype=float).copy()
    if state.shape != (state_size,):
        raise ValueError(f"zi must have shape ({state_size},)")
    output = np.empty_like(signal)
    for index, sample in enumerate(signal):
        value = numerator[0] * sample + (state[0] if state_size else 0.0)
        for state_index in range(state_size - 1):
            state[state_index] = numerator[state_index + 1] * sample + state[state_index + 1] - denominator[state_index + 1] * value
        if state_size:
            state[-1] = numerator[-1] * sample - denominator[-1] * value
        output[index] = value
    return (output, state) if return_state else output


def filtfilt(b: Array, a: Array, x: Array, padlen: int | None = None) -> Array:
    numerator, denominator = _normalized_coefficients(b, a)
    signal = _real_vector(x)
    if not len(signal):
        return signal.copy()
    if padlen is None:
        padlen = 3 * max(len(numerator), len(denominator))
    if padlen < 0 or padlen >= len(signal):
        raise ValueError("padlen must be non-negative and shorter than the signal")
    if padlen:
        left = 2 * signal[0] - signal[1:padlen + 1][::-1]
        right = 2 * signal[-1] - signal[-padlen - 1:-1][::-1]
        extended = np.concatenate((left, signal, right))
    else:
        extended = signal.copy()
    initial = lfilter_zi(numerator, denominator)
    forward, _ = lfilter(numerator, denominator, extended, zi=initial * extended[0], return_state=True)
    backward, _ = lfilter(numerator, denominator, forward[::-1], zi=initial * forward[-1], return_state=True)
    result = backward[::-1]
    return result[padlen:-padlen] if padlen else result


def median_filter(x: Array, window_size: int = 7) -> Array:
    signal = _real_vector(x)
    if window_size < 1 or window_size % 2 == 0:
        raise ValueError("window_size must be a positive odd integer")
    if not len(signal):
        return signal.copy()
    half = window_size // 2
    padded = np.pad(signal, (half, half), mode="symmetric")
    windows = np.lib.stride_tricks.sliding_window_view(padded, window_size)
    return np.median(windows, axis=-1)


def hampel_filter(x: Array, window_size: int = 9, n_sigma: float = 3.0, replace_with: str = "median") -> Array:
    signal = _real_vector(x)
    if window_size < 1 or window_size % 2 == 0 or n_sigma <= 0:
        raise ValueError("window_size must be odd and positive; n_sigma must be positive")
    if replace_with not in {"median", "mean"}:
        raise ValueError("replace_with must be 'median' or 'mean'")
    if not len(signal):
        return signal.copy()
    half = window_size // 2
    padded = np.pad(signal, (half, half), mode="symmetric")
    windows = np.lib.stride_tricks.sliding_window_view(padded, window_size)
    medians = np.median(windows, axis=-1)
    deviations = np.median(np.abs(windows - medians[:, None]), axis=-1)
    threshold = n_sigma * 1.4826 * deviations
    result = signal.copy()
    outliers = np.abs(signal - medians) > threshold
    result[outliers] = medians[outliers] if replace_with == "median" else np.mean(windows[outliers], axis=-1)
    return result


def baseline_correction(x: Array, mode: str = "none", baseline_samples: int | None = None, epsilon: float = 1e-12) -> Array:
    signal = _real_vector(x)
    key = mode.lower()
    if key == "none":
        return signal.copy()
    count = len(signal) if baseline_samples is None else baseline_samples
    if count < 1 or count > len(signal):
        raise ValueError("baseline_samples must be between 1 and signal length")
    baseline = float(np.mean(signal[:count]))
    if key == "difference":
        return signal - baseline
    if key == "relative":
        if abs(baseline) <= epsilon:
            raise ZeroDivisionError("relative baseline is zero")
        return (signal - baseline) / baseline
    if key == "fractional":
        if abs(baseline) <= epsilon:
            raise ZeroDivisionError("fractional baseline is zero")
        return (signal - baseline) / abs(baseline)
    raise ValueError("mode must be none, difference, relative, or fractional")


def response_features(x: Array, axis: Array | None = None, baseline_samples: int | None = None, fs: float | None = None) -> dict[str, float]:
    signal = _real_vector(x)
    if not len(signal):
        raise ValueError("signal must be non-empty")
    coordinate = np.arange(len(signal), dtype=float) if axis is None else _real_vector(axis, "axis")
    if len(coordinate) != len(signal) or (len(coordinate) > 1 and np.any(np.diff(coordinate) <= 0)):
        raise ValueError("axis must be increasing and match signal length")
    baseline_count = max(1, int(np.ceil(len(signal) * 0.1))) if baseline_samples is None else baseline_samples
    if baseline_count < 1 or baseline_count > len(signal):
        raise ValueError("baseline_samples must be between 1 and signal length")
    baseline = float(np.mean(signal[:baseline_count]))
    deviation = signal - baseline
    peak_index = int(np.argmax(np.abs(signal)))
    response_peak_index = int(np.argmax(np.abs(deviation)))
    peak_delta = float(deviation[response_peak_index])
    tail_count = max(1, int(np.ceil(len(signal) * 0.1)))
    if len(signal) == 1:
        slopes = np.zeros(1)
    else:
        slopes = np.empty_like(signal)
        slopes[0] = (signal[1] - signal[0]) / (coordinate[1] - coordinate[0])
        slopes[-1] = (signal[-1] - signal[-2]) / (coordinate[-1] - coordinate[-2])
        if len(signal) > 2:
            slopes[1:-1] = (signal[2:] - signal[:-2]) / (coordinate[2:] - coordinate[:-2])
    low, high = baseline + 0.1 * peak_delta, baseline + 0.9 * peak_delta
    if peak_delta >= 0:
        crossed_low = np.flatnonzero(signal >= low)
        crossed_high = np.flatnonzero(signal >= high)
    else:
        crossed_low = np.flatnonzero(signal <= low)
        crossed_high = np.flatnonzero(signal <= high)
    rise_time = float(coordinate[crossed_high[0]] - coordinate[crossed_low[0]]) if len(crossed_low) and len(crossed_high) else float("nan")
    area = float(np.sum((signal[:-1] + signal[1:]) * np.diff(coordinate) / 2)) if len(signal) > 1 else 0.0
    if fs is None and len(signal) > 1 and np.allclose(np.diff(coordinate), np.diff(coordinate)[0]):
        fs = 1 / float(np.diff(coordinate)[0])
    if fs is not None and fs > 0:
        fft_length = 1 << (len(signal) - 1).bit_length()
        spectrum = np.abs(fft_radix2(signal, fft_length))[:fft_length // 2 + 1]
        frequencies = np.arange(len(spectrum), dtype=float) * fs / fft_length
        spectral_centroid = float(np.dot(frequencies, spectrum) / np.sum(spectrum)) if np.sum(spectrum) else 0.0
    else:
        spectral_centroid = float("nan")
    return {
        "baseline": baseline,
        "peak": float(signal[peak_index]),
        "peak_abs_deviation": float(abs(peak_delta)),
        "peak_index": float(peak_index),
        "peak_axis": float(coordinate[peak_index]),
        "response_peak_index": float(response_peak_index),
        "response_peak_axis": float(coordinate[response_peak_index]),
        "steady_state": float(np.mean(signal[-tail_count:])),
        "area": area,
        "slope_max": float(np.max(slopes)),
        "slope_min": float(np.min(slopes)),
        "rise_time_10_90": rise_time,
        "energy": float(np.dot(signal, signal)),
        "spectral_centroid": spectral_centroid,
    }
