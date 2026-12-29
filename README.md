# ReleaseLens

**Explainable Multi-Source Deployment Risk Prediction for Microservices: A Pre-Deployment AI Approach to DevOps Failure Prevention**

## Abstract

ReleaseLens estimates which candidate service is most likely to fail its first readiness check. A shared model combines Git and developer history, Jenkins builds, Terraform changes, Kubernetes signals and Prometheus measurements. The React interface displays a ranked list, class confidence, signed TreeSHAP effects and operator guidance. A local experiment paired public Git statistics with simulated operational inputs and real HTTP probes. On 480 held-out candidates, fused XGBoost reached 0.809 ROC-AUC compared with 0.563 for commit-only XGBoost. The system prioritized a failing service in 98 of 127 affected releases. Its recommendations remain advisory.

![ReleaseLens risk overview](dashboard.png)

## Quick start with Docker

Run from the folder containing Dockerfile. The first build needs internet access. Use Docker Desktop in Linux container mode or Docker Engine with BuildKit. The packaged CPU library targets Linux x86-64.

```sh
docker build --platform linux/amd64 -t releaselens:2 .
docker run --rm --platform linux/amd64 -p 127.0.0.1:8000:8000 releaselens:2
```

Visit [the dashboard](http://127.0.0.1:8000) and [API docs](http://127.0.0.1:8000/docs). The image includes the trained model, metrics and UI. It needs no live services. Stop with Ctrl+C. Keep the unauthenticated server local.

## Direct run and training

Use Python 3.12 on Linux x86-64 with libgomp1 and Git. Use Node 22 with npm to build the frontend from source. The submission ZIP also includes the built ui/dist folder so you can skip the npm command when using that copy.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
(cd ui && npm ci && npm run build)
python -m unittest -v
python -m uvicorn app:app --port 8000
```

The included data, model and dashboard support an offline demo once dependencies are installed. If the root URL shows 404, build the UI before restarting Uvicorn. If port 8000 is occupied, change the first Docker port or the Uvicorn port.

## Demonstrate a prediction

Open **Load JSON**, select [release-642.json](examples/release-642.json), and read the highest-ranked service before running the reveal. Alternatively send the same file via HTTP.

```sh
curl --fail-with-body -H "Content-Type: application/json" --data-binary @examples/release-642.json http://127.0.0.1:8000/api/predict
python replay.py 642 --reveal
```

Catalog receives 81.2% failure risk. Its CPU rose 33.7 percentage points to 87.1%. The lab subsequently recorded a capacity failure. Release 645 illustrates a missed contract fault. The dashboard supports edits, local JSON export and a full evaluation view.

| Failure risk | Action | Operator response |
|---|---|---|
| Below 30% | Proceed | Check readiness and keep the stable image available. |
| 30% to below 70% | Canary | Start with 5% traffic, then compare latency and errors before expanding. |
| 70% or higher | Rollback | Hold unreleased candidates. If already exposed and unhealthy, check migration compatibility, restore the stable revision and verify recovery. |

The API never executes these actions. Confidence is the estimated probability of the predicted binary class. SHAP effects have log-odds units. The 50% evaluation cutoff is independent of the action bands.

## Reproduce the experiment

Run after stopping the API. The default seed replays 2,400 service checks from the bundled anonymized Git statistics. The commands replace generated data and model files. The lab opens three temporary loopback ports.

```sh
python lab.py
python train.py
python analysis.py
python -m unittest -v
```

| Model | Precision | Recall | F1 | ROC-AUC |
|---|---:|---:|---:|---:|
| XGBoost | .733 | .462 | .567 | .809 |
| Random Forest | .721 | .505 | .594 | .793 |
| Logistic Regression | .667 | .424 | .518 | .725 |
| Neural Network | .690 | .484 | .569 | .760 |
| Prometheus only | .704 | .272 | .392 | .656 |
| Git only | .550 | .120 | .196 | .563 |

## Project guide

1. [Architecture, module map and implementation sequence](docs/01-architecture.md)
2. [Dataset, label, preprocessing and experiment design](LAB.md) and [live source configuration](collectors/README.md)
3. [API and training pipeline](docs/03-backend.md)
4. [Dashboard workflow and result format](docs/04-demo.md)
5. [All ten comparisons and ranking results](docs/05-evaluation.md)
6. [Abstract, conclusion and future work](docs/06-findings.md)
7. [Submission checklist and viva questions](docs/07-submission.md)

## Conclusion and future scope

In the controlled experiment, the combined model separated failed from healthy candidates better than any individual source by ROC-AUC. Random Forest had higher F1. XGBoost missed 99 failures at the binary cutoff and 42 failures fell into Proceed. Retain readiness checks and contract tests. Validate on independent snapshots and observed outcomes from multiple real deployments, measure calibration and choose thresholds based on operational costs before any use as a release gate.
