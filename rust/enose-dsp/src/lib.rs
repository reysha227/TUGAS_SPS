use std::f64::consts::PI;

pub fn convolve(signal: &[f64], kernel: &[f64]) -> Vec<f64> {
    if signal.is_empty() || kernel.is_empty() {
        return Vec::new();
    }
    let mut result = vec![0.0; signal.len() + kernel.len() - 1];
    for (index, coefficient) in kernel.iter().enumerate() {
        for (sample, value) in signal.iter().enumerate() {
            result[index + sample] += coefficient * value;
        }
    }
    result
}

pub fn dft(signal: &[f64]) -> (Vec<f64>, Vec<f64>) {
    let length = signal.len();
    let mut real = vec![0.0; length];
    let mut imaginary = vec![0.0; length];
    for bin in 0..length {
        for (index, sample) in signal.iter().enumerate() {
            let angle = -2.0 * PI * (bin * index) as f64 / length as f64;
            real[bin] += sample * angle.cos();
            imaginary[bin] += sample * angle.sin();
        }
    }
    (real, imaginary)
}

pub fn fft(signal: &[f64]) -> Result<(Vec<f64>, Vec<f64>), &'static str> {
    let length = signal.len();
    if length == 0 || !length.is_power_of_two() {
        return Err("FFT input length must be a non-zero power of two");
    }
    if length == 1 {
        return Ok((signal.to_vec(), vec![0.0]));
    }
    let mut real = signal.to_vec();
    let mut imaginary = vec![0.0; length];
    let bits = length.trailing_zeros();
    for index in 0..length {
        let reversed = index.reverse_bits() >> (usize::BITS - bits);
        if reversed > index {
            real.swap(index, reversed);
            imaginary.swap(index, reversed);
        }
    }
    let mut block = 2;
    while block <= length {
        let half = block / 2;
        for start in (0..length).step_by(block) {
            for offset in 0..half {
                let angle = -2.0 * PI * offset as f64 / block as f64;
                let wr = angle.cos();
                let wi = angle.sin();
                let even = start + offset;
                let odd = even + half;
                let tr = wr * real[odd] - wi * imaginary[odd];
                let ti = wr * imaginary[odd] + wi * real[odd];
                let er = real[even];
                let ei = imaginary[even];
                real[even] = er + tr;
                imaginary[even] = ei + ti;
                real[odd] = er - tr;
                imaginary[odd] = ei - ti;
            }
        }
        block *= 2;
    }
    Ok((real, imaginary))
}

fn symmetric_index(mut index: isize, length: usize) -> usize {
    if length <= 1 {
        return 0;
    }
    let end = length as isize;
    while index < 0 || index >= end {
        if index < 0 {
            index = -index - 1;
        } else {
            index = 2 * end - index - 1;
        }
    }
    index as usize
}

fn odd_window(window: usize) -> Result<(), &'static str> {
    if window == 0 || window % 2 == 0 {
        Err("window size must be a positive odd integer")
    } else {
        Ok(())
    }
}

pub fn moving_average(signal: &[f64], window: usize) -> Result<Vec<f64>, &'static str> {
    odd_window(window)?;
    if signal.is_empty() {
        return Ok(Vec::new());
    }
    let half = (window / 2) as isize;
    Ok((0..signal.len())
        .map(|index| {
            let sum: f64 = (-(half)..=half)
                .map(|offset| signal[symmetric_index(index as isize + offset, signal.len())])
                .sum();
            sum / window as f64
        })
        .collect())
}

pub fn median_filter(signal: &[f64], window: usize) -> Result<Vec<f64>, &'static str> {
    odd_window(window)?;
    if signal.is_empty() {
        return Ok(Vec::new());
    }
    let half = (window / 2) as isize;
    Ok((0..signal.len())
        .map(|index| {
            let mut values: Vec<f64> = (-(half)..=half)
                .map(|offset| signal[symmetric_index(index as isize + offset, signal.len())])
                .collect();
            values.sort_by(f64::total_cmp);
            values[window / 2]
        })
        .collect())
}

pub fn hampel_filter(signal: &[f64], window: usize, n_sigma: f64) -> Result<Vec<f64>, &'static str> {
    odd_window(window)?;
    if !n_sigma.is_finite() || n_sigma <= 0.0 {
        return Err("n_sigma must be positive and finite");
    }
    if signal.is_empty() {
        return Ok(Vec::new());
    }
    let half = (window / 2) as isize;
    let mut output = signal.to_vec();
    for index in 0..signal.len() {
        let mut values: Vec<f64> = (-(half)..=half)
            .map(|offset| signal[symmetric_index(index as isize + offset, signal.len())])
            .collect();
        values.sort_by(f64::total_cmp);
        let median = values[window / 2];
        let mut deviations: Vec<f64> = values.iter().map(|value| (value - median).abs()).collect();
        deviations.sort_by(f64::total_cmp);
        let mad = deviations[window / 2];
        if (signal[index] - median).abs() > n_sigma * 1.4826 * mad {
            output[index] = median;
        }
    }
    Ok(output)
}

pub fn lfilter(b: &[f64], a: &[f64], signal: &[f64], initial_state: Option<&[f64]>) -> Result<(Vec<f64>, Vec<f64>), &'static str> {
    if b.is_empty() || a.is_empty() || a[0] == 0.0 {
        return Err("filter coefficients must be non-empty and a[0] must be non-zero");
    }
    let length = b.len().max(a.len());
    let mut numerator = vec![0.0; length];
    let mut denominator = vec![0.0; length];
    for (index, value) in b.iter().enumerate() {
        numerator[index] = *value / a[0];
    }
    for (index, value) in a.iter().enumerate() {
        denominator[index] = *value / a[0];
    }
    let state_len = length - 1;
    let mut state = initial_state.map_or_else(|| vec![0.0; state_len], |values| values.to_vec());
    if state.len() != state_len {
        return Err("initial state length does not match coefficient order");
    }
    let mut output = Vec::with_capacity(signal.len());
    for sample in signal {
        let value = numerator[0] * sample + state.first().copied().unwrap_or(0.0);
        for index in 0..state_len.saturating_sub(1) {
            state[index] = numerator[index + 1] * sample + state[index + 1] - denominator[index + 1] * value;
        }
        if state_len > 0 {
            state[state_len - 1] = numerator[state_len] * sample - denominator[state_len] * value;
        }
        output.push(value);
    }
    Ok((output, state))
}

fn steady_state(b: &[f64], a: &[f64]) -> Result<Vec<f64>, &'static str> {
    if b.is_empty() || a.is_empty() || a[0] == 0.0 {
        return Err("filter coefficients must be non-empty and a[0] must be non-zero");
    }
    let length = b.len().max(a.len());
    let numerator_sum: f64 = b.iter().sum::<f64>() / a[0];
    let denominator_sum: f64 = a.iter().sum::<f64>() / a[0];
    if denominator_sum == 0.0 {
        return Err("filter has zero DC denominator");
    }
    let steady_output = numerator_sum / denominator_sum;
    let mut increments = vec![0.0; length - 1];
    for index in 1..length {
        let coefficient_b = b.get(index).copied().unwrap_or(0.0) / a[0];
        let coefficient_a = a.get(index).copied().unwrap_or(0.0) / a[0];
        increments[index - 1] = coefficient_b - steady_output * coefficient_a;
    }
    let mut result = vec![0.0; increments.len()];
    let mut cumulative = 0.0;
    for index in (0..increments.len()).rev() {
        cumulative += increments[index];
        result[index] = cumulative;
    }
    Ok(result)
}

pub fn filtfilt(b: &[f64], a: &[f64], signal: &[f64]) -> Result<Vec<f64>, &'static str> {
    if signal.is_empty() {
        return Ok(Vec::new());
    }
    let padlen = 3 * b.len().max(a.len());
    if padlen >= signal.len() {
        return Err("signal must be longer than the default filtfilt padding");
    }
    let mut extended = Vec::with_capacity(signal.len() + 2 * padlen);
    for index in (1..=padlen).rev() {
        extended.push(2.0 * signal[0] - signal[index]);
    }
    extended.extend_from_slice(signal);
    for index in (signal.len() - padlen - 1..signal.len() - 1).rev() {
        extended.push(2.0 * signal[signal.len() - 1] - signal[index]);
    }
    let zi = steady_state(b, a)?;
    let initial_forward: Vec<f64> = zi.iter().map(|value| value * extended[0]).collect();
    let (forward, _) = lfilter(b, a, &extended, Some(&initial_forward))?;
    let reversed_forward: Vec<f64> = forward.iter().rev().copied().collect();
    let initial_backward: Vec<f64> = zi.iter().map(|value| value * forward[forward.len() - 1]).collect();
    let (backward, _) = lfilter(b, a, &reversed_forward, Some(&initial_backward))?;
    Ok(backward[padlen..backward.len() - padlen].iter().rev().copied().collect())
}

pub fn save_csv(
    path: &str,
    axis: &[f64],
    raw: &[f64],
    filtered: &[f64],
) -> Result<(), String> {
    if axis.len() != raw.len() || axis.len() != filtered.len() {
        return Err("axis, raw, and filtered lengths must match".to_string());
    }
    let mut content = String::from("axis,raw,filtered\n");
    for ((x, before), after) in axis.iter().zip(raw).zip(filtered) {
        content.push_str(&format!("{x:.17},{before:.17},{after:.17}\n"));
    }
    std::fs::write(path, content).map_err(|error| error.to_string())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn close(left: &[f64], right: &[f64], tolerance: f64) {
        assert_eq!(left.len(), right.len());
        for (a, b) in left.iter().zip(right) {
            assert!((a - b).abs() <= tolerance, "{a} != {b}");
        }
    }

    #[test]
    fn convolution_is_linear() {
        close(&convolve(&[1.0, 2.0, 3.0], &[1.0, 1.0]), &[1.0, 3.0, 5.0, 3.0], 1e-12);
    }

    #[test]
    fn direct_dft_and_fft_agree() {
        let signal = [1.0, 2.0, -1.0, 0.5, 3.0, 2.0, -2.0, 1.0];
        let direct = dft(&signal);
        let fast = fft(&signal).unwrap();
        close(&direct.0, &fast.0, 1e-10);
        close(&direct.1, &fast.1, 1e-10);
    }

    #[test]
    fn robust_filters_match_expected_edges() {
        close(&moving_average(&[1.0, 2.0, 3.0], 3).unwrap(), &[4.0 / 3.0, 2.0, 8.0 / 3.0], 1e-12);
        close(&median_filter(&[1.0, 100.0, 2.0], 3).unwrap(), &[1.0, 2.0, 2.0], 1e-12);
        close(&hampel_filter(&[1.0, 100.0, 2.0], 3, 3.0).unwrap(), &[1.0, 2.0, 2.0], 1e-12);
    }

    #[test]
    fn iir_and_zero_phase_filter_work() {
        let input: Vec<f64> = (0..200).map(|i| (i as f64 * 0.1).sin()).collect();
        let (forward, _) = lfilter(&[0.2, 0.2], &[1.0, -0.6], &input, None).unwrap();
        let zero_phase = filtfilt(&[0.2, 0.2], &[1.0, -0.6], &input).unwrap();
        assert_eq!(forward.len(), input.len());
        assert_eq!(zero_phase.len(), input.len());
        assert!(zero_phase.iter().all(|value| value.is_finite()));
    }
}
