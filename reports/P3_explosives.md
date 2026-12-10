# P3: explosives

**Run type:** full local dataset  
**Measured runtime:** 41.368 s  
**Seed:** 42 where stochastic model validation or perturbation is used

## Objective and provenance
This report is generated from the local data and actual output files for `explosives`. Raw files were read-only. Source labels are retained as supplied; where annotations are absent, supervised scores are omitted.

## Signal-processing method
For a finite impulse response kernel, linear convolution is

$$y[n]=\sum_k x[k]h[n-k].$$

Smoothing alternatives are compared on the same recorded channels. Frequency plots use the documented sampling axis only; where physical sampling frequency is absent, the report uses cycles/sample or cycles/axis-unit rather than claiming Hz. Spectral bin spacing is $\Delta f=f_s/N$; zero padding interpolates the DFT grid but does not add physical resolution.

Feature vectors use temporal and, where sampling permits, spectral descriptors. Standardization and model fitting are performed inside each validation fold. Group-aware or leave-one-mixture-out validation is used where record identity defines the experiment unit.

The classification measures are accuracy, balanced accuracy and macro-F1; regression uses $R^2$, RMSE and MAE. Fold/group variability is reported when it is meaningful. These measures describe only the observed data and split.

## Dataset-specific method and validation
Binary classification by source labels using 30/60/120/300-second prefixes, raw/SG and causal Butterworth order 4 at 0.03 Hz. Stratified folds; augmented-source lineage is not supplied.

## Measured results
| Prefix | Method | Accuracy | Balanced accuracy | Macro-F1 | Fold SD |
|---|---|---|---|---|---|
| 30 s | raw | 0.5452 | 0.5195 | 0.5161 | 0.0319 |
| 30 s | SG11_2 | 0.5452 | 0.5188 | 0.5149 | 0.0330 |
| 30 s | Butterworth4_causal | 0.6000 | 0.5676 | 0.5618 | 0.0418 |
| 60 s | raw | 0.6476 | 0.6326 | 0.6337 | 0.0181 |
| 60 s | SG11_2 | 0.6714 | 0.6501 | 0.6517 | 0.0181 |
| 60 s | Butterworth4_causal | 0.5452 | 0.5172 | 0.5124 | 0.0284 |
| 120 s | raw | 0.6524 | 0.6382 | 0.6393 | 0.0515 |
| 120 s | SG11_2 | 0.6310 | 0.6151 | 0.6160 | 0.0699 |
| 120 s | Butterworth4_causal | 0.6119 | 0.5925 | 0.5928 | 0.0332 |
| 300 s | raw | 0.6952 | 0.6814 | 0.6832 | 0.0756 |
| 300 s | SG11_2 | 0.6929 | 0.6809 | 0.6822 | 0.0691 |
| 300 s | Butterworth4_causal | 0.7024 | 0.6906 | 0.6920 | 0.0304 |

## Figures and machine-readable outputs
![Raw/filter and frequency-domain figure](../outputs/P3_explosives/filter_and_spectrum.png)

- Metrics: [metrics.json](../outputs/P3_explosives/metrics.json)
- Project analysis: [analysis.md](../outputs/P3_explosives/analysis.md)
- Additional per-project CSV tables and figures are stored alongside these files.

![Confusion matrix](../outputs/P3_explosives/confusion_matrix.png)

## Interpretation
Prefix-duration scores are measured from the first dict_keys(['30', '60', '120', '300']) seconds only. Butterworth causal output is used for online-style features, while filtfilt is shown only as an offline signal comparison; it is not used to compute prefix-validation results. Source lineage for augmented samples is unavailable.

## Limitations
- No additional dataset-specific limitation identified beyond the scope described above.

## Reproduction
`python scripts/run_all.py --project P3`
