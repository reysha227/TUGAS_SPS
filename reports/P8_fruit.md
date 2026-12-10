# P8: fruit

**Run type:** full local dataset  
**Measured runtime:** 19.966 s  
**Seed:** 42 where stochastic model validation or perturbation is used

## Objective and provenance
This report is generated from the local data and actual output files for `fruit`. Raw files were read-only. Source labels are retained as supplied; where annotations are absent, supervised scores are omitted.

## Signal-processing method
For a finite impulse response kernel, linear convolution is

$$y[n]=\sum_k x[k]h[n-k].$$

Smoothing alternatives are compared on the same recorded channels. Frequency plots use the documented sampling axis only; where physical sampling frequency is absent, the report uses cycles/sample or cycles/axis-unit rather than claiming Hz. Spectral bin spacing is $\Delta f=f_s/N$; zero padding interpolates the DFT grid but does not add physical resolution.

Feature vectors use temporal and, where sampling permits, spectral descriptors. Standardization and model fitting are performed inside each validation fold. Group-aware or leave-one-mixture-out validation is used where record identity defines the experiment unit. P8 uses within-day time-domain gas summaries and per-band NIR statistics; irregular streams are neither interpolated nor transformed with an FFT.

The classification measures are accuracy, balanced accuracy and macro-F1; regression uses $R^2$, RMSE and MAE. Fold/group variability is reported when it is meaningful. These measures describe only the observed data and split.

## Dataset-specific method and validation
Convert source timestamps to UTC epoch seconds, split sensor streams by UTC date, and join only common commodity/object/date sessions. Use daily modal source labels after sensor agreement; describe gas streams with time-domain robust summaries and six-band NIR with per-band medians/spreads. No interpolation or FFT is applied to irregular streams. Compare gas-only, NIR-only and fusion 1-NN with scaling inside leave-one-object-out folds.

## Measured results
| Features | Accuracy | Balanced accuracy | Macro-F1 | Object SD |
|---|---|---|---|---|
| gas_only | 0.5921 | 0.5155 | 0.5064 | 0.2484 |
| NIR_only | 0.7093 | 0.6125 | 0.6081 | 0.2387 |
| fusion | 0.7536 | 0.6613 | 0.6568 | 0.2311 |

| Coverage | Count |
|---|---|
| All matched objects | 69 |
| Complete 3-gas + NIR sets | 69 |
| Common object-day sessions | 856 |
| Labeled full-modality object-day sessions | 836 |
| Ambiguous-label sessions excluded | 20 |
| Distinct labeled object groups | 69 |

**Source-provided classes:** Ripe (448), Rotten (144), Intermediate fresh (88), Unripe (81), Fresh (75)

## Figures and machine-readable outputs
![Representative daily raw sensor trace; no FFT is applied](../outputs/P8_fruit/filter_and_spectrum.png)

- Metrics: [metrics.json](../outputs/P8_fruit/metrics.json)
- Project analysis: [analysis.md](../outputs/P8_fruit/analysis.md)
- Additional per-project CSV tables and figures are stored alongside these files.

![Observed UTC timestamp gaps used to inspect daily session boundaries](../outputs/P8_fruit/timestamp_gap_distribution.png)

![Confusion matrix](../outputs/P8_fruit/confusion_matrix.png)

## Interpretation
The date-matched dataset contains 836 labeled object-day sessions from 69 objects; leave-one-object-out keeps every date from a held-out object outside training. Fusion achieved accuracy 0.7536 and macro-F1 0.6568. The source contains the observed categories Ripe, Rotten, Intermediate fresh, Unripe, Fresh, not only the three rubric examples, and class balance is uneven. This is exploratory evidence from a limited set of objects, not a population-level ripeness-performance claim.

## Limitations
- Supervised evaluation includes 836 labeled object-day sessions from 69 distinct objects; all sessions from an object are held out together.
- Daily labels use the mode of source-provided labels within each sensor and UTC date, and are retained only when all available sensor labels agree and no sensor has a tied label mode; ambiguous sessions are excluded.
- Sensor feeds have distinct feed_id values, so cross-sensor matching uses the documented commodity, object ID, and common UTC date rather than feed_id.
- Irregular sampling is not resampled and no FFT is applied. Gas features are within-day robust time-domain summaries; NIR features are per-band daily medians and spreads.

## Reproduction
`python scripts/run_all.py --project P8`
