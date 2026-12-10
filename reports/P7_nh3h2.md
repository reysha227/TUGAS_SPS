# P7: nh3h2

**Run type:** full local dataset  
**Measured runtime:** 9.406 s  
**Seed:** 42 where stochastic model validation or perturbation is used

## Objective and provenance
This report is generated from the local data and actual output files for `nh3h2`. Raw files were read-only. Source labels are retained as supplied; where annotations are absent, supervised scores are omitted.

## Signal-processing method
For a finite impulse response kernel, linear convolution is

$$y[n]=\sum_k x[k]h[n-k].$$

Smoothing alternatives are compared on the same recorded channels. Frequency plots use the documented sampling axis only; where physical sampling frequency is absent, the report uses cycles/sample or cycles/axis-unit rather than claiming Hz. Spectral bin spacing is $\Delta f=f_s/N$; zero padding interpolates the DFT grid but does not add physical resolution.

Feature vectors use temporal and, where sampling permits, spectral descriptors. Standardization and model fitting are performed inside each validation fold. Group-aware or leave-one-mixture-out validation is used where record identity defines the experiment unit.

The classification measures are accuracy, balanced accuracy and macro-F1; regression uses $R^2$, RMSE and MAE. Fold/group variability is reported when it is meaningful. These measures describe only the observed data and split.

## Dataset-specific method and validation
Per-mixture temporal/spectral features with multi-output Ridge(alpha=1) and leave-one-concentration-mixture-out validation; standardization is inside each fold.

## Measured results
| Filter | Target | R² | RMSE (ppm) | MAE (ppm) | Residual p2.5/50/97.5 |
|---|---|---|---|---|---|
| raw | NH3_Gas_A | 0.9814 | 13.6648 | 10.5437 | [-21.769, 0.365, 26.276] |
| raw | H2_Gas_B | 0.9882 | 10.9302 | 7.5319 | [-18.096, 0.766, 31.603] |
| MA21 | NH3_Gas_A | 0.9860 | 11.8498 | 9.1428 | [-21.444, -1.421, 20.242] |
| MA21 | H2_Gas_B | 0.9832 | 13.0660 | 9.2060 | [-25.621, 1.105, 26.934] |
| SG21_2 | NH3_Gas_A | 0.9853 | 12.1600 | 9.5275 | [-20.935, 2.189, 19.292] |
| SG21_2 | H2_Gas_B | 0.9916 | 9.2453 | 6.6144 | [-18.008, 1.837, 25.064] |

## Figures and machine-readable outputs
![Raw/filter and frequency-domain figure](../outputs/P7_nh3h2/filter_and_spectrum.png)

- Metrics: [metrics.json](../outputs/P7_nh3h2/metrics.json)
- Project analysis: [analysis.md](../outputs/P7_nh3h2/analysis.md)
- Additional per-project CSV tables and figures are stored alongside these files.

![Held-out-mixture regression predictions](../outputs/P7_nh3h2/regression_predictions.png)

![Filter comparison on predicted responses](../outputs/P7_nh3h2/regression_filter_comparison.png)

![Example mixture spectra](../outputs/P7_nh3h2/mixture_spectra.png)

## Interpretation
Leave-one-concentration-mixture-out SG(21,2) evaluation yielded NH3 R² 0.9853 and H2 R² 0.9916. Residual percentiles summarize only 35 held-out mixtures; synthetic noise/drift results use the recorded seed and specified training-scale perturbation.

## Limitations
- No additional dataset-specific limitation identified beyond the scope described above.

## Reproduction
`python scripts/run_all.py --project P7`
