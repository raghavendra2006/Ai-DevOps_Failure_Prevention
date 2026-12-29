# Phase 4 • Five-minute demonstration

1. Open http://127.0.0.1:8000. The four-row example is illustrative. Checkout ranks first at 98.4% risk. Memory utilization at 88% has the largest absolute SHAP contribution.
2. Select inventory. Its 40.6% failure risk implies 59.4% success confidence. The Canary rule still applies because operational policy uses two thresholds. Edit CPU usage from 72 to 91 percent, leave the trend unchanged and recalculate. Risk rises to 78.9% and Rollback appears. This sensitivity test also changes the implied prior CPU level. Save JSON, then reset.
3. Use **Load JSON** with [release 642](../examples/release-642.json). The highest risk belongs to catalog. Check the explanation before revealing the response with the command below. Catalog's CPU rose from 53.4% to 87.1%. The testbed returned HTTP 503 on its capacity check.
4. Repeat using [release 645](../examples/release-645.json). Payments ranked last at 18.1% and returned HTTP 500 on a contract mismatch. The evidence supports keeping independent integration tests.
5. Open Evaluation. Identify the highest ROC-AUC and highest F1. Explain why a ranking tool still needs readiness checks.

```sh
python replay.py 642 --reveal
python replay.py 645 --reveal
python replay.py 646 > snapshot.json
```

## Response contract

The [complete example](../examples/release-642-prediction.json) contains highest_risk_service and an ordered results array, with service name as the tie breaker. Each row includes:

| Field | Interpretation |
|---|---|
| name, risk | Service name and estimated failure probability p |
| predicted_class, confidence | Failure if p ≥ 0.5, otherwise Success. Confidence equals max(p, 1 − p) |
| action, guidance | Rule-based decision and safe operator steps |
| main_feature, reason | Largest absolute TreeSHAP contribution and its direction |
| base, shap | Baseline log odds and signed feature contributions |

The sigmoid of base plus the sum of SHAP values equals the failure probability. Bar widths are scaled to the strongest contribution within each service. Red raises the margin and green lowers it. SHAP describes model behavior. Confidence describes the predicted class and does not measure calibration or guarantee success.

![Ranked service demo](../dashboard.png)

![Release 642](replay.png)
