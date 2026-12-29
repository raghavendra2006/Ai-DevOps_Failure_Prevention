"""Local, read-only prediction service. No cluster credentials required."""

import json
from pathlib import Path

import numpy as np
import xgboost as xgb
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from schema import FEATURES, GUIDANCE, Release, action

ROOT = Path(__file__).parent
model = xgb.Booster(params={"nthread": 2})
model.load_model(ROOT / "model.json")
if model.feature_names != FEATURES:
    raise RuntimeError("Feature order has changed. Retrain with python train.py")
app = FastAPI(title="ReleaseLens • Deployment risk", version="2.0")
LABELS = {
    "churn": "Code churn",
    "files": "Changed file count",
    "experience": "Prior commit count",
    "fail_rate": "Build failure rate",
    "changes": "Infrastructure change count",
    "restarts": "Pod restart count",
    "cpu": "CPU utilization",
    "memory": "Memory utilization",
    "cpu_trend": "CPU change over 15 minutes",
    "memory_trend": "Memory change over 15 minutes",
}


class Prediction(BaseModel):
    name: str
    risk: float
    confidence: float
    predicted_class: str
    action: str
    guidance: str
    main_feature: str
    reason: str
    base: float
    shap: dict[str, float]


class Ranking(BaseModel):
    highest_risk_service: str
    results: list[Prediction]


@app.get("/api/demo", response_model=Release)
def demo():
    return json.loads((ROOT / "demo.json").read_text())


@app.get("/api/metrics")
def metrics():
    return json.loads((ROOT / "metrics.json").read_text())


@app.get("/api/summary")
def summary():
    return json.loads((ROOT / "summary.json").read_text())


@app.get("/api/health")
def health():
    return {"status": "ready", "model": "XGBoost", "features": FEATURES}


def explain(service, key, effect):
    value = getattr(service, key)
    if key.endswith("_trend"):
        display = f"{value * 100:+.1f} percentage points"
    elif key in ("fail_rate", "cpu", "memory"):
        display = f"{value:.1%}"
    else:
        display = str(value)
    direction = "raises" if effect > 0 else "lowers"
    return f"{LABELS[key]} ({display}) {direction} the estimate relative to the model baseline."


@app.post("/api/predict", response_model=Ranking)
def predict(release: Release):
    """Rank one release by service risk. Only include data available before deployment."""
    values = [[getattr(s, f) for f in FEATURES] for s in release.services]
    matrix = xgb.DMatrix(np.asarray(values), feature_names=FEATURES, nthread=1)
    effects = model.predict(matrix, pred_contribs=True)
    results = []
    for service, score, row in zip(release.services, model.predict(matrix), effects):
        risk = float(score)
        shap = dict(zip(FEATURES, map(float, row[:-1])))
        top = max(shap, key=lambda key: abs(shap[key]))
        advice = action(risk)
        results.append(
            {
                "name": service.name,
                "risk": risk,
                "confidence": max(risk, 1 - risk),
                "predicted_class": "Failure" if risk >= 0.5 else "Success",
                "action": advice,
                "guidance": GUIDANCE[advice],
                "main_feature": top,
                "reason": explain(service, top, shap[top]),
                "base": float(row[-1]),
                "shap": shap,
            }
        )
    results.sort(key=lambda r: (-r["risk"], r["name"]))
    return {"highest_risk_service": results[0]["name"], "results": results}


if (ROOT / "ui/dist").is_dir():
    app.mount("/", StaticFiles(directory=ROOT / "ui/dist", html=True))
