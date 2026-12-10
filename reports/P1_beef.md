# P1: beef

**Run type:** full local dataset  
**Measured runtime:** 12.438 s  
**Seed:** 42 where stochastic model validation or perturbation is used

## Objective and provenance
This report is generated from the local data and actual output files for `beef`. Raw files were read-only. Source labels are retained as supplied; where annotations are absent, supervised scores are omitted.

## Signal-processing method
For a finite impulse response kernel, linear convolution is

$$y[n]=\sum_k x[k]h[n-k].$$

Smoothing alternatives are compared on the same recorded channels. Frequency plots use the documented sampling axis only; where physical sampling frequency is absent, the report uses cycles/sample or cycles/axis-unit rather than claiming Hz. Spectral bin spacing is $\Delta f=f_s/N$; zero padding interpolates the DFT grid but does not add physical resolution.

Feature vectors use temporal and, where sampling permits, spectral descriptors. Standardization and model fitting are performed inside each validation fold. Group-aware or leave-one-mixture-out validation is used where record identity defines the experiment unit.

The classification measures are accuracy, balanced accuracy and macro-F1; regression uses $R^2$, RMSE and MAE. Fold/group variability is reported when it is meaningful. These measures describe only the observed data and split.

## Dataset-specific method and validation
Compare raw, moving average (15/61 min) and Savitzky-Golay signals. LDA uses 10-minute-strided samples and leave-one-beef-cut-out validation; TVC and categorical labels remain source targets.

## Measured results
**Classification: leave-one-cut-out**

| Input | Accuracy | Balanced accuracy | Macro-F1 | Cut SD |
|---|---|---|---|---|
| raw | 0.7571 | 0.5819 | 0.5844 | 0.0814 |
| MA15 | 0.7568 | 0.5827 | 0.5870 | 0.0824 |
| MA61 | 0.7568 | 0.5856 | 0.5891 | 0.0845 |
| SG11 | 0.7575 | 0.5822 | 0.5860 | 0.0808 |

**TVC regression**

| Input | R² | MAE | RMSE |
|---|---|---|---|
| raw | 0.4107 | 0.6091 | 0.8633 |
| MA15 | 0.3807 | 0.6161 | 0.8850 |
| MA61 | 0.3609 | 0.6207 | 0.8990 |
| SG11 | 0.3926 | 0.6140 | 0.8765 |

## Figures and machine-readable outputs
![Raw/filter and frequency-domain figure](../outputs/P1_beef/filter_and_spectrum.png)

- Metrics: [metrics.json](../outputs/P1_beef/metrics.json)
- Project analysis: [analysis.md](../outputs/P1_beef/analysis.md)
- Additional per-project CSV tables and figures are stored alongside these files.

![Confusion matrix](../outputs/P1_beef/confusion_matrix.png)

## Interpretation
MA(15) leave-one-cut-out accuracy was 0.7568 (cut-level SD 0.0824); TVC regression R² was 0.3807 with MAE 0.6161. Compare against the raw and MA(61)/SG alternatives in the table: a smoother is not assumed to improve prediction.

## Limitations
- No additional dataset-specific limitation identified beyond the scope described above.

## Reproduction
`python scripts/run_all.py --project P1`
