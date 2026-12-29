# Phase 3 • Backend and training

Use the [root instructions](../README.md) to start the API. Swagger UI is available at /docs when its external assets are reachable. An [offline OpenAPI specification](../examples/openapi.json) is included.

| Route | Purpose |
|---|---|
| GET /api/health | Ready status, deployed model and ordered fields |
| GET /api/demo | Four illustrative candidates, valid POST body |
| POST /api/predict | Validate and rank a pre-release batch |
| GET /api/metrics | Four fused models and six single-source controls |
| GET /api/summary | Split, ranking hits, expected random hits and policy outcomes |
| GET / | Dashboard after building ui/dist |

```sh
curl --fail-with-body -H 'Content-Type: application/json' --data-binary @examples/release-642.json http://127.0.0.1:8000/api/predict
```

Send an object with a services array of 1–100 unique names. Names accept letters, digits, dots, underscores and hyphens up to 64 characters. Each service requires the ten numbers in [LAB.md](../LAB.md). Pydantic returns HTTP 422 with a detail array for an invalid request. An incomplete snapshot fails the entire batch. If a previous dashboard scenario is visible, the error refers to the attempted replacement.

## Training

Run from the repository root after installing requirements.

```sh
python train.py
python analysis.py
python -m unittest -v
```

train.py loads data.csv and trains the following estimators on the same initial releases. XGBoost uses binary logistic probabilities with 85 trees, maximum depth 3 and learning rate 0.075. Random Forest uses 160 trees with minimum leaf size 5. Logistic Regression uses standard scaling with up to 1,000 iterations. The ReLU neural network has two hidden layers of 32 and 16 units, Adam optimization and early stopping within the training partition. The stochastic estimators use seed 17. Each single-source control reuses the same XGBoost settings with a restricted input list.

The deployment model is fixed to XGBoost for ranking and built-in tree explanations. Training replaces model.json, metrics.json, holdout.csv and summary.json. Restart the server or rebuild the image afterward. Keep the reference files together. The regression tests and report describe the shipped seed and dataset.

analysis.py reloads the deployed model, recomputes the 480 test probabilities and checks the saved predictions and summary. test_app.py additionally scores these candidates through FastAPI in their original groups and verifies SHAP reconstruction, confidence and main contributor. Only the served estimator is saved. The other models are reproducible comparisons.

## Implementation boundaries

The Docker image contains the serving components. Run training, the lab and live collection in the host environment. The local service does not persist payloads or require an external database. Before allowing remote clients, add authentication, TLS and request limits. Protect live plans and access tokens.
