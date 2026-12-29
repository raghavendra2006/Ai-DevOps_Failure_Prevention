# ReleaseLens

**Explainable Multi-Source Deployment Risk Prediction for Microservices**

*A Pre-Deployment AI Approach to DevOps Failure Prevention*

ReleaseLens helps engineers decide which microservice to inspect before a release. It ranks candidates by the probability of failing their first readiness check, explains each score with TreeSHAP, and recommends **Proceed**, **Canary**, or **Rollback**. The operator retains control of every deployment.

[Quick start](#quick-start) · [Dashboard walkthrough](#dashboard-walkthrough) · [API](#api) · [Local development](#local-development) · [Evaluation](#evaluation) · [Troubleshooting](#troubleshooting)

![ReleaseLens dashboard showing four ranked services, input signals and feature contributions for checkout](dashboard.png)

## Quick start

Use Docker to run the dashboard and API with the included model. The demo requires no cloud account, cluster, or CI credentials.

### 1. Check prerequisites

Install [Docker Desktop](https://docs.docker.com/get-started/get-docker/) in Linux container mode or Docker Engine with BuildKit. Start Docker and confirm that the following command displays both client and server information.

```sh
docker version
```

The first build downloads dependencies. The image targets Linux AMD64. ARM machines need AMD64 emulation.

### 2. Get the project

**From GitHub**, install Git and run these commands.

```sh
git clone https://github.com/raghavendra2006/Ai-DevOps_Failure_Prevention.git
cd Ai-DevOps_Failure_Prevention
```

**From the submission ZIP**, extract the archive and open a terminal inside `ReleaseLens-Final/ReleaseLens`. Skip the clone command.

Run all remaining commands from the directory containing `Dockerfile`, `app.py`, and `model.json`.

### 3. Build the image

```sh
docker build --platform linux/amd64 -t releaselens:2 .
```

The build compiles the React dashboard and bundles it with FastAPI, the trained XGBoost model, and the evaluation files.

### 4. Start the application

```sh
docker run --rm --platform linux/amd64 -p 127.0.0.1:8000:8000 releaselens:2
```

Leave this terminal running. The server has no authentication, so keep it bound to the local machine. Press **Ctrl+C** in this terminal when finished.

### 5. Verify the installation

| Open in your browser | Expected result |
|---|---|
| [Health check](http://127.0.0.1:8000/api/health) | JSON with `"status": "ready"`, model `XGBoost`, and ten features |
| [Dashboard](http://127.0.0.1:8000/) | Four demo services with `checkout` ranked first |
| [Interactive API documentation](http://127.0.0.1:8000/docs) | Swagger UI with five API endpoints |

## Dashboard walkthrough

1. **Inspect the ranking.** Select `checkout`. The demo estimates 98.4% failure risk. Memory utilization at 88% has the largest absolute contribution.
2. **Test a change.** Select `inventory` → **Edit signals**. Change CPU usage from `72` to `91` and select **Recalculate risk**. The estimate rises from 40.6% to 78.9%, changing the recommendation from Canary to Rollback.
3. **Save the scenario.** Select **Save JSON** to download the edited inputs. Select **Reset demo** to restore the original values.
4. **Replay a test release.** Select **Load JSON** and open [examples/release-642.json](examples/release-642.json). The model ranks `catalog` first at 81.2% risk. The lab recorded a capacity failure for that service.
5. **Examine a missed failure.** Load [examples/release-645.json](examples/release-645.json). The model assigned `payments` only 18.1% risk, yet the service failed its contract check. This example shows why independent tests remain necessary.
6. **Compare models.** Open **Evaluation** to inspect the ten experiments and the observed failure counts for each action.

### Interpret a prediction

| Estimated failure risk | Recommendation | Operator response |
|---|---|---|
| Below 30% | Proceed | Keep normal readiness checks and retain the stable image. |
| 30% to below 70% | Canary | Start with 5% of traffic. Compare errors and latency before expanding. |
| 70% or higher | Rollback | Hold an unreleased candidate. If a live candidate is unhealthy, check migration compatibility, restore the stable revision, and verify recovery. |

**Risk** is the estimated failure probability. **Class confidence** is the probability assigned to the more likely outcome. For example, 40.6% failure risk means 59.4% success confidence. The model uses 50% for binary classification, while the operator policy uses the two thresholds above.

**TreeSHAP** shows how each feature shifts the model's baseline log odds. Red bars increase the estimate and green bars decrease it. These contributions explain model behavior and do not establish causality.

## API

With the server running, open a second terminal in the project directory. Submit the same snapshot used in the walkthrough.

```sh
curl --fail-with-body -H "Content-Type: application/json" --data-binary "@examples/release-642.json" http://127.0.0.1:8000/api/predict
```

In Windows PowerShell, use `curl.exe` in place of `curl`. The [full response](examples/release-642-prediction.json) names `catalog` as `highest_risk_service`. Its first result includes the estimated risk, class confidence, main reason, signed contributions, and recommended action.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Check readiness and model inputs |
| GET | `/api/demo` | Retrieve a valid four-service request |
| POST | `/api/predict` | Rank 1–100 uniquely named candidates |
| GET | `/api/metrics` | Retrieve model scores and confusion counts |
| GET | `/api/summary` | Retrieve split sizes, ranking hits, and policy outcomes |

Send an object containing a `services` array. Each service requires a name and all ten [feature values](LAB.md). The API expects fractions, so enter 87.1% CPU as `0.871` and a rise of 33.7 percentage points as `0.337`. Exclude observed outcomes from the request.

## How it works

| Source | Pre-release features |
|---|---|
| Git | Lines added plus deleted, files changed |
| Developer history | Prior commits by the author |
| Jenkins | Fraction of failed or unstable recent builds |
| Terraform | Number of managed resources changing |
| Kubernetes | Pod restarts with matching BackOff event evidence |
| Prometheus | Current CPU and memory use, plus their signed 15-minute changes |

The [collector](collectors/README.md) converts source data into one record per candidate. FastAPI validates the batch, scores it with XGBoost, computes TreeSHAP contributions, and returns the ranked results to React or a CI client. The [architecture guide](docs/01-architecture.md) maps each component to its source file.

## Local development

Use this path to modify the application, run tests, or retrain the models. The Docker quick start already includes everything needed for the demo.

### 1. Set up Python

Use Linux x86-64 with Python 3.12, the Python virtual environment module, Git, and `libgomp1`. The following commands use a POSIX shell.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

### 2. Build the dashboard

Use Node.js 22 and npm. Skip this step if your extracted submission already contains `ui/dist/index.html` and you have not modified the frontend.

```sh
cd ui
npm ci
npm run build
cd ..
```

### 3. Test and run

Stop any Docker instance using port 8000. Run the tests, then start the local server.

```sh
python -m unittest -v
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

The reference project has **17 tests** covering source parsing, fault injection, input validation, release policy, and prediction consistency across all 480 held-out candidates.

### 4. Reproduce the experiment

Stop the server first. The following commands overwrite the generated dataset, model, and evaluation outputs. Use a separate working copy if you need to preserve custom results.

```sh
python lab.py
python train.py
python analysis.py
python -m unittest -v
```

| Script | What to verify |
|---|---|
| [lab.py](lab.py) | Three local HTTP services generate 2,400 labeled checks in [data.csv](data.csv). |
| [train.py](train.py) | Four fused models and six single-source controls produce [metrics.json](metrics.json), [holdout.csv](holdout.csv), [summary.json](summary.json), and the deployed `model.json`. |
| [analysis.py](analysis.py) | The saved model reproduces the held-out probabilities and release summary. |

Restart Uvicorn or rebuild the Docker image to serve the updated model. To inspect an individual release, export its inputs first and reveal the outcomes separately.

```sh
python replay.py 642 > snapshot.json
python replay.py 642 --reveal
```

## Evaluation

The lab paired public Flask commit statistics with simulated operational histories and injected readiness faults. It trained on releases 1–640 and tested on releases 641–800. The test set contained **480 checks**, including **184 failures**.

| Model | Precision | Recall | F1 | ROC-AUC |
|---|---:|---:|---:|---:|
| XGBoost | **0.733** | 0.462 | 0.567 | **0.809** |
| Random Forest | 0.721 | **0.505** | **0.594** | 0.793 |
| Logistic Regression | 0.667 | 0.424 | 0.518 | 0.725 |
| Neural Network | 0.690 | 0.484 | 0.569 | 0.760 |
| Prometheus only | 0.704 | 0.272 | 0.392 | 0.656 |
| Git only | 0.550 | 0.120 | 0.196 | 0.563 |

XGBoost achieved the highest ROC-AUC and ranked a failing service first in **98 of 127 affected releases**. Random Forest achieved the highest F1 at the 50% classification cutoff. See the [full comparison](docs/05-evaluation.md) for all ten models and the [evaluation screenshot](docs/evaluation.png).

**Limitations.** The fault generator depends on the input signals by design. The model missed 99 failures at the classification cutoff, and 42 failures fell in the Proceed band. The live connectors were tested with fixtures. Validate the model and thresholds against independent deployment outcomes before relying on them for release decisions.

## Troubleshooting

| Symptom | Resolution |
|---|---|
| Docker cannot connect to the daemon | Start Docker Desktop or Docker Engine and rerun `docker version`. |
| Port 8000 is occupied | Change the Docker mapping to `127.0.0.1:8001:8000` or pass `--port 8001` to Uvicorn. Use port 8001 in local URLs. |
| The API responds but the dashboard returns 404 | Build `ui/dist` and restart Uvicorn. |
| A prediction returns HTTP 422 | Check the response's `detail` field. Compare names, units, and required inputs with [demo.json](demo.json). |
| Swagger UI fails to load offline | Open the bundled [OpenAPI specification](examples/openapi.json). |

## Further reading

- [Data provenance and label definition](LAB.md) · [Live collector setup](collectors/README.md)
- [Backend and training guide](docs/03-backend.md) · [Five-minute demonstration](docs/04-demo.md)
- [Research abstract, conclusions, and references](docs/06-findings.md) · [Submission checklist and viva questions](docs/07-submission.md)
