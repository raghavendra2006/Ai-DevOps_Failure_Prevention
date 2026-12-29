"""Read-only inference service. No credentials or cluster access required."""
import json
from pathlib import Path
from typing import Annotated
import numpy as np
import xgboost as xgb
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, model_validator

ROOT = Path(__file__).parent
model = xgb.Booster(params={"nthread": 2})
model.load_model(ROOT / "model.json")
app = FastAPI(title="Deployment risk API", version="1.0")
Count = Annotated[int, Field(ge=0, le=10**9)]
Fraction = Annotated[float, Field(ge=0, le=1)]
LABELS = dict(churn="Lines changed", files="Files changed", experience="Prior author commits",
              fail_rate="Build failure rate", changes="Infrastructure changes",
              restarts="Pod restarts", cpu="CPU utilization", memory="Memory utilization")


class Service(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: str = Field(pattern=r"^[A-Za-z0-9_.-]{1,64}$")
    churn: Count
    files: Count
    experience: Count
    fail_rate: Fraction
    changes: Count
    restarts: Count
    cpu: Fraction
    memory: Fraction


class Release(BaseModel):
    model_config = ConfigDict(extra="forbid")
    services: list[Service] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def unique_services(self):
        if len({s.name for s in self.services}) != len(self.services):
            raise ValueError("Duplicate service name")
        return self


def action(risk):
    return "Rollback" if risk >= .7 else "Canary" if risk >= .3 else "Proceed"


@app.get("/api/demo")
def demo():
    return json.loads((ROOT / "demo.json").read_text())


@app.get("/api/metrics")
def metrics():
    return json.loads((ROOT / "metrics.json").read_text())


@app.post("/api/predict")
def predict(release: Release):
    fields = model.feature_names
    values = [[getattr(s, f) for f in fields] for s in release.services]
    matrix = xgb.DMatrix(np.asarray(values), feature_names=fields, nthread=1)
    effects = model.predict(matrix, pred_contribs=True)
    results = []
    for service, score, row in zip(release.services, model.predict(matrix), effects):
        risk = float(score)
        shap = dict(zip(fields, map(float, row[:-1])))
        top = max(shap, key=lambda key: abs(shap[key]))
        direction = "raises" if shap[top] > 0 else "lowers"
        value = getattr(service, top)
        display = f"{value:.1%}" if top in ("fail_rate", "cpu", "memory") else str(value)
        reason = f"The value for {LABELS[top].lower()} ({display}) {direction} predicted risk relative to the model baseline."
        results.append(dict(name=service.name, risk=risk, confidence=max(risk, 1-risk),
                            action=action(risk), reason=reason, base=float(row[-1]), shap=shap))
    return {"results": sorted(results, key=lambda r: -r["risk"])}


if (ROOT / "ui/dist").is_dir():
    app.mount("/", StaticFiles(directory=ROOT / "ui/dist", html=True))
