# ReleaseLens audit and completion notes

Review date: 2026-12-31. Scope: local workspace at commit b07f19114b34cbd3a1867011499ac83af080f521 and an isolated regeneration copy. This is not a production certification.

## Verdict
The local research demo works, but is not validated as a production release gate. Its testbed uses simulated operations and injected readiness faults (lab.py). Keep independent checks and human decisions.

## Coverage
Ranking, FastAPI, React, four model comparisons, TreeSHAP and advisory actions are present (README.md, train.py, app.py, ui/main.jsx). Live collectors exist but were not tested against real systems.
LIME was not demonstrated. A risk probability is not a validated uncertainty interval. In test_app.py, `test_all_holdout_predictions` checks that the sigmoid of the base margin plus summed SHAP contributions matches risk on all 480 synthetic holdout rows.

## Verification
The original workspace and a regeneration copy using the existing venv each passed 17 tests. In a separate isolated clone, a fresh Python 3.11 venv installed the requirements and passed 17 tests in 6.339 seconds. `npm ci` and the frontend build also succeeded. These checks establish neither Docker compatibility nor real-world validation.
Regenerated XGBoost: precision 0.733, recall 0.462, F1 0.567, ROC-AUC 0.809 on 480 later testbed checks. Random forest F1 was 0.594. These are not production accuracy estimates.
The dashboard recalculated an edited signal and round-tripped JSON; health returned 200. Replay 645 gave payments 18.1% Proceed, but reveal reported incompatible-contract. The testbed has 42 failures in 239 Proceed-band checks.
The regenerated model.json differed in one serialized line; data.csv showed a line-ending warning. Byte-identical reproduction was not established. The updated frontend built successfully in 6.62 seconds.

## Priorities before real-world use
First, keep independent release checks. Validate live source identity, timestamps, stale or missing signals and pre-decision cutoffs; the collector reads sequentially (collectors/README.md).
Next, obtain independent real release labels and evaluate on later unseen releases. Assess calibration, error costs, drift and thresholds with owners; the split test alone cannot prove live timestamp integrity.
Finally, decide whether LIME is required, run a Docker walkthrough, and exercise connectors on authorized test systems. Keep submission claims aligned with evidence.

## Data provenance
The lab combines public Flask commit statistics with generated operational payloads and feature-linked injected readiness faults. Its later test releases are from the same controlled process, not independent real deployments.
The collector defines Git churn and author-history, Jenkins outcome fraction, Terraform action counts, Kubernetes restarts and BackOff, and Prometheus CPU and memory signals. Missing telemetry fails collection rather than silently appearing healthy.

## Separate offline evaluation

From the project root in PowerShell, run ` .\.venv\Scripts\python.exe evaluate.py` with the existing environment (Python 3.11.15 here). The command reads data.csv and prints JSON to standard output. It fits a new in-memory classifier and leaves the saved model, API thresholds and training outputs unchanged.

The input data.csv had SHA-256 `3B4ED0CE87FD68460450CF7375373BAD617FDA0CC001335FAD86333CA90EA710`. The evaluator uses train.load_split to validate rows and reserve the latest releases after flooring 80% of the sorted unique release count. It takes the first three quarters of the remaining releases (rounded down) for training and the rest for validation. All services in a release stay together.

| Partition | Release IDs | Releases | Service checks | Failed |
| --- | --- | ---: | ---: | ---: |
| Train | 1-480 | 480 | 1440 | 500 |
| Validation | 481-640 | 160 | 480 | 175 |
| Test | 641-800 | 160 | 480 | 184 |

The classifier uses train.boosted (85 trees, depth 3, learning rate 0.075, seed 17, two jobs) and only schema.FEATURES. It fits once on training rows. Each service check has equal weight. The positive label is failed=1 (HTTP 500 or 503). Validation maximizes positive-class F1 over thresholds 0.01 through 0.99 in steps of 0.01, including scores equal to the cutoff and choosing the highest cutoff on ties. The selected threshold was **0.25** with validation F1 **0.6995**. The model and threshold were frozen before scoring test rows.

Test results were 150 true positives, 113 false positives, 34 false negatives and 183 true negatives. Precision was 0.5703, recall 0.8152 and F1 0.6711. ROC-AUC on raw probabilities was 0.8042.

Test Brier score (mean squared probability error) was 0.1758. Expected calibration error was 0.0852, the count-weighted mean absolute gap between average predicted risk and observed failure fraction across ten equal-width probability bins. Bins include the lower edge and exclude the upper edge except that the final bin includes 1. JSON lists counts and both means for every occupied bin. For example, the 85 checks in [0.20, 0.30) averaged 24.7% predicted risk and 36.5% observed failures. No recalibration was fitted.

These are synthetic readiness outcomes from one generator. The final releases were already examined in the original benchmark. This run changes the training size and cutoff, so differences cannot isolate the effect of threshold tuning. Service checks within a release can be correlated, some bins are small, and calibration depends on binning. This single split provides no uncertainty intervals, evidence of live signal timing, or estimate of deployment costs. Independent later real releases and owner-defined error costs are still needed before choosing an operational threshold.
