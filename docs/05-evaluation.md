# Phase 5 • Evaluation

Use releases 1–640 for training and 641–800 for testing. The test set contains 184 failed and 296 healthy candidates from 160 releases. Each model sees the same test rows. Classification uses p ≥ 0.5. No policy tuning is performed on this split.

| Estimator | Precision | Recall | F1 | ROC-AUC | TP | FP | FN | TN |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| XGBoost | 0.733 | 0.462 | 0.567 | 0.809 | 85 | 31 | 99 | 265 |
| Random forest | 0.721 | 0.505 | 0.594 | 0.793 | 93 | 36 | 91 | 260 |
| Logistic regression | 0.667 | 0.424 | 0.518 | 0.725 | 78 | 39 | 106 | 257 |
| Neural network | 0.690 | 0.484 | 0.569 | 0.760 | 89 | 40 | 95 | 256 |
| Git only | 0.550 | 0.120 | 0.196 | 0.563 | 22 | 18 | 162 | 278 |
| Developer only | 0.000 | 0.000 | 0.000 | 0.496 | 0 | 0 | 184 | 296 |
| Jenkins only | 0.567 | 0.277 | 0.372 | 0.588 | 51 | 39 | 133 | 257 |
| Terraform only | 0.562 | 0.321 | 0.408 | 0.607 | 59 | 46 | 125 | 250 |
| Kubernetes only | 0.667 | 0.217 | 0.328 | 0.600 | 40 | 20 | 144 | 276 |
| Prometheus only | 0.704 | 0.272 | 0.392 | 0.656 | 50 | 21 | 134 | 275 |

The first four estimators use all sources. Git only is the commit-only baseline with churn and file count. Each remaining single-source control restricts XGBoost to its own input group. Precision is TP/(TP+FP), recall is TP/(TP+FN), F1 is their harmonic mean and ROC-AUC measures discrimination across thresholds. Precision is reported as zero when no positives are predicted.

XGBoost gained 0.246 ROC-AUC over Git alone and 0.153 over Prometheus, the strongest single source by ROC-AUC. Random Forest was strongest on recall and F1. The XGBoost model missed 99 of 184 failures at 0.50. Ranking and alert classification answer different questions.

## Per-service ranking and release policy

Of 127 releases containing a failure, a failing service was ranked first in 98 (77.2%). A uniform choice would hit 61.33 in expectation, computed by summing the fraction of failing candidates in each release. Healthy releases do not count toward this conditional measure.

| Rule | Candidates | Failed | Observed failure share |
|---|---:|---:|---:|
| Proceed below 0.30 | 239 | 42 | 17.6% |
| Canary from 0.30 to below 0.70 | 187 | 96 | 51.3% |
| Rollback at 0.70 or higher | 54 | 46 | 85.2% |

These thresholds are illustrative. The 42 Proceed misses justify independent checks even at low scores. The study measures predictions before actions. It cannot count failures prevented. The synthetic fault rules, limited Git source and one temporal split restrict generalization.

## Evidence files

[metrics.json](../metrics.json) contains one object per model with model, precision, recall, f1, auc, tn, fp, fn and tp. [holdout.csv](../holdout.csv) contains release, name, failed and risk for each test case. [summary.json](../summary.json) records release-level ranking and action counts. Reproduce the comparison using the [training instructions](03-backend.md).

![Evaluation](evaluation.png)
