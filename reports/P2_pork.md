# P2: pork

**Run type:** full local dataset  
**Measured runtime:** 26.696 s  
**Seed:** 42 where stochastic model validation or perturbation is used

## Objective and provenance
This report is generated from the local data and actual output files for `pork`. Raw files were read-only. Source labels are retained as supplied; where annotations are absent, supervised scores are omitted.

## Signal-processing method
For a finite impulse response kernel, linear convolution is

$$y[n]=\sum_k x[k]h[n-k].$$

Smoothing alternatives are compared on the same recorded channels. Frequency plots use the documented sampling axis only; where physical sampling frequency is absent, the report uses cycles/sample or cycles/axis-unit rather than claiming Hz. Spectral bin spacing is $\Delta f=f_s/N$; zero padding interpolates the DFT grid but does not add physical resolution.

Feature vectors use temporal and, where sampling permits, spectral descriptors. Standardization and model fitting are performed inside each validation fold. Group-aware or leave-one-mixture-out validation is used where record identity defines the experiment unit.

The classification measures are accuracy, balanced accuracy and macro-F1; regression uses $R^2$, RMSE and MAE. Fold/group variability is reported when it is meaningful. These measures describe only the observed data and split.

## Dataset-specific method and validation
Per-record temporal/spectral descriptors with raw, MA(11), SG(11,2), k-NN (k=5), shrinkage LDA, stratified 5-fold validation, and paired 1%-feature-scale synthetic dither.

## Measured results
| Features | Model | Accuracy | Balanced accuracy | Macro-F1 | Fold SD |
|---|---|---|---|---|---|
| raw | LDA | 0.9119 | 0.9119 | 0.9105 | 0.0310 |
| raw | kNN_k5 | 0.8548 | 0.8548 | 0.8523 | 0.0155 |
| MA11 | LDA | 0.9357 | 0.9357 | 0.9340 | 0.0181 |
| MA11 | kNN_k5 | 0.8881 | 0.8881 | 0.8859 | 0.0322 |
| SG11_2 | LDA | 0.9167 | 0.9167 | 0.9146 | 0.0304 |
| SG11_2 | kNN_k5 | 0.8595 | 0.8595 | 0.8604 | 0.0213 |

## Figures and machine-readable outputs
![Raw/filter and frequency-domain figure](../outputs/P2_pork/filter_and_spectrum.png)

- Metrics: [metrics.json](../outputs/P2_pork/metrics.json)
- Project analysis: [analysis.md](../outputs/P2_pork/analysis.md)
- Additional per-project CSV tables and figures are stored alongside these files.

![DFT windowing and zero-padding comparison](../outputs/P2_pork/dft_window_padding.png)

![Confusion matrix](../outputs/P2_pork/confusion_matrix.png)

## Interpretation
The paired dither evaluation perturbs held-out records only; no perturbed twin of a test recording is inserted in its training fold. Compare LDA and k-NN across raw, MA and SG representations; the observed ranking is dataset-specific and does not establish a universal smoothing benefit.

## Limitations
- No additional dataset-specific limitation identified beyond the scope described above.

## Reproduction
`python scripts/run_all.py --project P2`
