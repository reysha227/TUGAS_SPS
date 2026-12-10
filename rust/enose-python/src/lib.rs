use enose_dsp::{
    convolve, dft, fft, filtfilt, hampel_filter, lfilter, median_filter, moving_average,
    save_csv as write_csv,
};
use pyo3::exceptions::{PyIOError, PyValueError};
use pyo3::prelude::*;

#[pyfunction(name = "convolve")]
fn py_convolve(signal: Vec<f64>, kernel: Vec<f64>) -> Vec<f64> {
    convolve(&signal, &kernel)
}

#[pyfunction(name = "dft")]
fn py_dft(signal: Vec<f64>) -> (Vec<f64>, Vec<f64>) {
    dft(&signal)
}

#[pyfunction(name = "fft")]
fn py_fft(signal: Vec<f64>) -> PyResult<(Vec<f64>, Vec<f64>)> {
    fft(&signal).map_err(PyValueError::new_err)
}

#[pyfunction(name = "moving_average")]
fn py_moving_average(signal: Vec<f64>, window: usize) -> PyResult<Vec<f64>> {
    moving_average(&signal, window).map_err(PyValueError::new_err)
}

#[pyfunction(name = "median_filter")]
fn py_median_filter(signal: Vec<f64>, window: usize) -> PyResult<Vec<f64>> {
    median_filter(&signal, window).map_err(PyValueError::new_err)
}

#[pyfunction(name = "hampel_filter")]
fn py_hampel_filter(signal: Vec<f64>, window: usize, n_sigma: f64) -> PyResult<Vec<f64>> {
    hampel_filter(&signal, window, n_sigma).map_err(PyValueError::new_err)
}

#[pyfunction(name = "lfilter")]
fn py_lfilter(b: Vec<f64>, a: Vec<f64>, signal: Vec<f64>) -> PyResult<Vec<f64>> {
    lfilter(&b, &a, &signal, None)
        .map(|result| result.0)
        .map_err(PyValueError::new_err)
}

#[pyfunction(name = "filtfilt")]
fn py_filtfilt(b: Vec<f64>, a: Vec<f64>, signal: Vec<f64>) -> PyResult<Vec<f64>> {
    filtfilt(&b, &a, &signal).map_err(PyValueError::new_err)
}

#[pyfunction]
fn save_csv(path: &str, axis: Vec<f64>, raw: Vec<f64>, filtered: Vec<f64>) -> PyResult<()> {
    write_csv(path, &axis, &raw, &filtered).map_err(PyIOError::new_err)
}

#[pymodule]
fn enose_dsp(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(py_convolve, module)?)?;
    module.add_function(wrap_pyfunction!(py_dft, module)?)?;
    module.add_function(wrap_pyfunction!(py_fft, module)?)?;
    module.add_function(wrap_pyfunction!(py_moving_average, module)?)?;
    module.add_function(wrap_pyfunction!(py_median_filter, module)?)?;
    module.add_function(wrap_pyfunction!(py_hampel_filter, module)?)?;
    module.add_function(wrap_pyfunction!(py_lfilter, module)?)?;
    module.add_function(wrap_pyfunction!(py_filtfilt, module)?)?;
    module.add_function(wrap_pyfunction!(save_csv, module)?)?;
    module.add("__version__", "0.1.0")?;
    Ok(())
}
