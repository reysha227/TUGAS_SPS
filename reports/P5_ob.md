# P5: ob

**Run type:** full local dataset  
**Measured runtime:** 18.582 s  
**Seed:** 42 where stochastic model validation or perturbation is used

## Objective and provenance
This report is generated from the local data and actual output files for `ob`. Raw files were read-only. Source labels are retained as supplied; where annotations are absent, supervised scores are omitted.

## Signal-processing method
For a finite impulse response kernel, linear convolution is

$$y[n]=\sum_k x[k]h[n-k].$$

Smoothing alternatives are compared on the same recorded channels. Frequency plots use the documented sampling axis only; where physical sampling frequency is absent, the report uses cycles/sample or cycles/axis-unit rather than claiming Hz. Spectral bin spacing is $\Delta f=f_s/N$; zero padding interpolates the DFT grid but does not add physical resolution.

Feature vectors use temporal and, where sampling permits, spectral descriptors. Standardization and model fitting are performed inside each validation fold. Group-aware or leave-one-mixture-out validation is used where record identity defines the experiment unit.

The classification measures are accuracy, balanced accuracy and macro-F1; regression uses $R^2$, RMSE and MAE. Fold/group variability is reported when it is meaningful. These measures describe only the observed data and split.

## Dataset-specific method and validation
Compare raw 450-value patterns, SG smoothing and SG derivative per 0.2 V. Shrinkage LDA uses stratified 5-fold CV; PCA is descriptive only.

## Measured results
| Representation | Accuracy | Balanced accuracy | Macro-F1 | Fold SD |
|---|---|---|---|---|
| raw_450 | 1.0000 | 1.0000 | 1.0000 | 0.0000 |
| SG_derivative_per_V | 1.0000 | 1.0000 | 1.0000 | 0.0000 |
| SG_smoothed | 1.0000 | 1.0000 | 1.0000 | 0.0000 |

## Figures and machine-readable outputs
![Raw/filter and frequency-domain figure](../outputs/P5_ob/filter_and_spectrum.png)

- Metrics: [metrics.json](../outputs/P5_ob/metrics.json)
- Project analysis: [analysis.md](../outputs/P5_ob/analysis.md)
- Additional per-project CSV tables and figures are stored alongside these files.

![Descriptive PCA projection](../outputs/P5_ob/pca.png)

![Confusion matrix](../outputs/P5_ob/confusion_matrix.png)

## Interpretation
Stratified 5-fold LDA on the SG-smoothed representation achieved accuracy 1.0000 and macro-F1 1.0000. This score is a within-dataset estimate; class repetitions were not associated with a verified independent batch ID.

## Limitations
- No additional dataset-specific limitation identified beyond the scope described above.

## Reproduction
`python scripts/run_all.py --project P5`
