# P4: polymer

**Run type:** full local dataset  
**Measured runtime:** 9.578 s  
**Seed:** 42 where stochastic model validation or perturbation is used

## Objective and provenance
This report is generated from the local data and actual output files for `polymer`. Raw files were read-only. Source labels are retained as supplied; where annotations are absent, supervised scores are omitted.

## Signal-processing method
For a finite impulse response kernel, linear convolution is

$$y[n]=\sum_k x[k]h[n-k].$$

Smoothing alternatives are compared on the same recorded channels. Frequency plots use the documented sampling axis only; where physical sampling frequency is absent, the report uses cycles/sample or cycles/axis-unit rather than claiming Hz. Spectral bin spacing is $\Delta f=f_s/N$; zero padding interpolates the DFT grid but does not add physical resolution.

Feature vectors use temporal and, where sampling permits, spectral descriptors. Standardization and model fitting are performed inside each validation fold. Group-aware or leave-one-mixture-out validation is used where record identity defines the experiment unit.

The classification measures are accuracy, balanced accuracy and macro-F1; regression uses $R^2$, RMSE and MAE. Fold/group variability is reported when it is meaningful. These measures describe only the observed data and split.

## Dataset-specific method and validation
Segment the 56 channels into complete 80-sample cycles; compare SG(9,2) derivative detections at 4x-MAD with normalized correlation peaks against the first-cycle template. Threshold counts are algorithmic only without onset ground truth; Welch/STFT retain the documented 30-second sample interval.

## Measured results
| Measure | Observed value |
|---|---|
| Recording samples | 3800 |
| Channels | 56 |
| Complete 80-sample cycles | 47 |
| Trailing samples excluded | 40 |
| Mean derivative-threshold detections per cycle/channel | 2.9673 |
| Mean first-cycle template matches per channel | 14.4821 |
| Normalized template-correlation threshold | 0.8000 |
| Supervised model | Not run; no source ground truth |

## Figures and machine-readable outputs
![Raw/filter and frequency-domain figure](../outputs/P4_polymer/filter_and_spectrum.png)

- Metrics: [metrics.json](../outputs/P4_polymer/metrics.json)
- Project analysis: [analysis.md](../outputs/P4_polymer/analysis.md)
- Additional per-project CSV tables and figures are stored alongside these files.

![Full-record short-time Fourier transform](../outputs/P4_polymer/stft.png)

## Interpretation
The measured file yields 47 complete 80-sample blocks and 40 remaining samples. The SG-derivative and normalized first-cycle correlation methods provide algorithmic counts only; no ground-truth onset times or cycle labels exist for validating either method.

## Limitations
- The source workbook exposes only a single 56-channel raw sheet and no per-cycle analyte/concentration ground truth; classification/regression would require invented labels.
- The documentation describes 80 samples per exposure, but the workbook has 3800 rows; 47 complete 80-sample cycles plus 40 trailing samples were segmented as an explicit working assumption.
- Derivative-threshold and first-cycle template-correlation counts are algorithmic detections, not verified exposure onsets; the template threshold is fixed at 0.8 and no ground-truth timing is available.

## Reproduction
`python scripts/run_all.py --project P4`
