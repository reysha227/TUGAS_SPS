# P6: calibration

**Run type:** full local dataset  
**Measured runtime:** 63.962 s  
**Seed:** 42 where stochastic model validation or perturbation is used

## Objective and provenance
This report is generated from the local data and actual output files for `calibration`. Raw files were read-only. Source labels are retained as supplied; where annotations are absent, supervised scores are omitted.

## Signal-processing method
For a finite impulse response kernel, linear convolution is

$$y[n]=\sum_k x[k]h[n-k].$$

Smoothing alternatives are compared on the same recorded channels. Frequency plots use the documented sampling axis only; where physical sampling frequency is absent, the report uses cycles/sample or cycles/axis-unit rather than claiming Hz. Spectral bin spacing is $\Delta f=f_s/N$; zero padding interpolates the DFT grid but does not add physical resolution.

Feature vectors use temporal and, where sampling permits, spectral descriptors. Standardization and model fitting are performed inside each validation fold. Group-aware or leave-one-mixture-out validation is used where record identity defines the experiment unit.

The classification measures are accuracy, balanced accuracy and macro-F1; regression uses $R^2$, RMSE and MAE. Fold/group variability is reported when it is meaningful. These measures describe only the observed data and split.

## Dataset-specific method and validation
Audit values below -1000 and exact -5000; compare MA(7), median(7), Hampel(9,3) and SG(11,2). Chemical labels are parsed from filenames only if the pattern is explicit.

## Measured results
| Audit measure | Observed value |
|---|---|
| Source recordings | 419 |
| Processed recordings | 419 |
| Any value < -1000 | 378/419 (90.21%) |
| Any exact -5000 | 8/419 (1.91%) |
| Filename chemical/concentration classes | 42 |
| Shared classes across source folders | 42 |

**Cross-folder and reference-gas results**

```json
{
  "jiaozhdf_to_jiaozhun": {
    "train_recordings": 210,
    "test_recordings": 209,
    "shared_joint_classes": 42,
    "accuracy": 0.028708133971291867,
    "balanced_accuracy": 0.02857142857142857,
    "macro_f1": 0.0029660673793326852
  },
  "reference_gas_adaptation": {
    "jiaozhdf_to_jiaozhun": {
      "high_silhouette": {
        "reference_chemical_code": "jiaben",
        "train_reference_records_excluded_from_model": 15,
        "held_out_reference_records_excluded_from_evaluation": 15,
        "silhouette_on_train_only": 0.41178288624515785,
        "offset_estimated_only_from_designated_reference_records": true,
        "before": {
          "accuracy": 0.03608247422680412,
          "balanced_accuracy": 0.035897435897435895,
          "macro_f1": 0.0101010101010101
        },
        "after": {
          "accuracy": 0.06701030927835051,
          "balanced_accuracy": 0.06666666666666667,
          "macro_f1": 0.03845481324061495
        }
      },
      "low_silhouette": {
        "reference_chemical_code": "yiquan",
        "train_reference_records_excluded_from_model": 15,
        "held_out_reference_records_excluded_from_evaluation": 15,
        "silhouette_on_train_only": -0.35606840097843967,
        "offset_estimated_only_from_designated_reference_records": true,
        "before": {
          "accuracy": 0.05154639175257732,
          "balanced_accuracy": 0.05128205128205128,
          "macro_f1": 0.0272336359292881
        },
        "after": {
          "accuracy": 0.041237113402061855,
          "balanced_accuracy": 0.041025641025641026,
          "macro_f1": 0.02017094017094017
        }
      }
    },
    "jiaozhun_to_jiaozhdf": {
      "high_silhouette": {
        "reference_chemical_code": "yisuanyizhi",
        "train_reference_records_excluded_from_model": 14,
        "held_out_reference_records_excluded_from_evaluation": 15,
        "silhouette_on_train_only": 0.5530043191150372,
        "offset_estimated_only_from_designated_reference_records": true,
        "before": {
          "accuracy": 0.1076923076923077,
          "balanced_accuracy": 0.1076923076923077,
          "macro_f1": 0.05671602654081564
        },
        "after": {
          "accuracy": 0.02564102564102564,
          "balanced_accuracy": 0.02564102564102564,
          "macro_f1": 0.001282051282051282
        }
      },
      "low_silhouette": {
        "reference_chemical_code": "yichun",
        "train_reference_records_excluded_from_model": 15,
        "held_out_reference_records_excluded_from_evaluation": 15,
        "silhouette_on_train_only": -0.12774896392211488,
        "offset_estimated_only_from_designated_reference_records": true,
        "before": {
          "accuracy": 0.08205128205128205,
          "balanced_accuracy": 0.08205128205128205,
          "macro_f1": 0.0440457869076453
        },
        "after": {
          "accuracy": 0.08717948717948718,
          "balanced_accuracy": 0.08717948717948718,
          "macro_f1": 0.045246691437357565
        }
      }
    }
  },
  "jiaozhun_to_jiaozhdf": {
    "train_recordings": 209,
    "test_recordings": 210,
    "shared_joint_classes": 42,
    "accuracy": 0.08571428571428572,
    "balanced_accuracy": 0.08571428571428572,
    "macro_f1": 0.035683053540196394
  }
}
```

## Figures and machine-readable outputs
![Raw/filter and frequency-domain figure](../outputs/P6_calibration/filter_and_spectrum.png)

- Metrics: [metrics.json](../outputs/P6_calibration/metrics.json)
- Project analysis: [analysis.md](../outputs/P6_calibration/analysis.md)
- Additional per-project CSV tables and figures are stored alongside these files.

![Batch-held-out confusion matrix](../outputs/P6_calibration/batch_confusion_matrix.png)

## Interpretation
The audit counted values below -1000 in 378/419 recordings and exact -5000 values in 8/419. These different conditions are not treated as interchangeable; the per-record quality table preserves counts and run lengths.

## Limitations
- Full denominator is 419 source recordings; smoke-run denominator is 419 and is recorded separately.

## Reproduction
`python scripts/run_all.py --project P6`
