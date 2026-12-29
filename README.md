# ReleaseLens

**Explainable Multi-Source Deployment Risk Prediction for Microservices**  
A Pre-Deployment AI Approach to DevOps Failure Prevention

ReleaseLens ranks candidate services by predicted failure probability, explains the scores with TreeSHAP and recommends a release strategy. It makes no cluster changes. This research prototype uses public Flask Git metadata with simulated operations and injected HTTP faults. Its probabilities have not been calibrated on production deployments.

## Start the demonstration

Run from the repository root with Docker on Linux x86-64 or Docker Desktop using linux/amd64.

```sh
docker build --platform linux/amd64 -t releaselens .
docker run --rm -p 127.0.0.1:8000:8000 releaselens
```

Open http://127.0.0.1:8000 and http://127.0.0.1:8000/docs for the API. The image contains the trained model and dashboard. It serves locally without a database or external credentials. Keep the unauthenticated API on a trusted network.

### Run directly on Ubuntu with Python 3.12, libgomp1 and Node 22

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
(cd ui && npm ci && npm run build)
python -m unittest -v
python -m uvicorn app:app --port 8000
```

### Five-minute viva demonstration

1. Select checkout. Its 50% build failure rate is the strongest contributor by absolute SHAP magnitude. Red bars increase the log odds and green bars reduce them.
2. Select inventory and edit infrastructure changes from 2 to 3. The score moves from about 51% to 82%. Explain that this is a model response to an edited input, not evidence that adding one resource causes an incident.
3. Reset the demo. Review catalog, where zero restarts lower risk. Open Evaluation and compare the fused model with the six separate signals.
4. Submit the same data from a terminal. The first item in results is the priority for review.

```sh
curl --fail-with-body -H 'Content-Type: application/json' --data-binary @demo.json http://127.0.0.1:8000/api/predict
```

Use Load JSON to review a snapshot in the dashboard. See [collector setup](collectors/README.md) for private snapshots, required access and the eight feature definitions. The API accepts 1–100 uniquely named services. Fractions use 0–1 in JSON and percentages in the editor. Invalid inputs return HTTP 422. GET /api/demo supplies example inputs and GET /api/metrics returns measured comparisons and confusion counts.

## Release policy

| Risk | Advice | Operator steps |
|---|---|---|
| Below 30% | Proceed | Run normal health checks and retain the stable image digest. |
| 30% to below 70% | Canary | Send 5% traffic to the candidate. Compare readiness, errors and latency against the stable version before increasing traffic. |
| 70% or above | Rollback | Block an unreleased candidate. If already exposed and unhealthy, return traffic to the previous healthy revision, verify readiness and check migration compatibility before any data changes. |

Class confidence is max(p, 1 − p). It describes the more likely binary class and does not quantify uncertainty in the estimated probability. Policy cutoffs are illustrative and separate from the 50% evaluation threshold.

## Reproduce the study

Follow [LAB.md](LAB.md) to recreate data.csv or use the bundled version. In the activated environment run the following, then restart the API to load new artifacts.

```sh
python train.py
python analysis.py
python -m unittest -v
```

Training overwrites model.json and metrics.json. Releases 1–640 train the models. Releases 641–800 remain together for testing. Neither service name, release ID nor outcome is a feature. The neural network stops using an internal training subset. XGBoost supplies native TreeSHAP contributions in log odds. The sigmoid of the base plus all eight contributions reconstructs the score.

| Model | Precision | Recall | F1 | ROC-AUC |
|---|---:|---:|---:|---:|
| Fused XGBoost | .838 | .661 | .739 | .893 |
| Random forest | .833 | .636 | .722 | .881 |
| Logistic regression | .744 | .527 | .617 | .835 |
| Neural network | .714 | .212 | .327 | .767 |
| Kubernetes only | .596 | .600 | .598 | .710 |
| Git only | .538 | .170 | .258 | .515 |

Full results are in [metrics.json](metrics.json). Among 110 test releases with failures, the highest-ranked service failed in 100. A uniform choice would yield 55 hits in expectation. Of 266 Proceed recommendations, 23 failed. This experiment measures recovery of the fault scheduler's multi-source pattern. Before operational use, collect independent outcomes, validate on later local releases, check calibration and set thresholds from the costs of missed failures and unnecessary holds.

## References

- [Flask source history](https://github.com/pallets/flask/tree/2c1b30d0503cfb064f1cb252e6614a06915a362a)
- [Chen and Guestrin, XGBoost, KDD 2016](https://doi.org/10.1145/2939672.2939785)
- [Lundberg et al., From local explanations to global understanding with explainable AI for trees, 2020](https://doi.org/10.1038/s42256-019-0138-9)
- [Scikit-learn model evaluation](https://scikit-learn.org/stable/modules/model_evaluation.html)
