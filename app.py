"""Local, read-only prediction service. No cluster credentials required."""

import json
from pathlib import Path

import numpy as np
import xgboost as xgb
from fastapi import FastAPI, Request
from fastapi.openapi.docs import (
    get_redoc_html,
    get_swagger_ui_html,
    get_swagger_ui_oauth2_redirect_html,
)
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from schema import FEATURES, GUIDANCE, Release, action

ROOT = Path(__file__).parent
model = xgb.Booster(params={"nthread": 2})
model.load_model(ROOT / "model.json")
if model.feature_names != FEATURES:
    raise RuntimeError("Feature order has changed. Retrain with python train.py")
app = FastAPI(
    title="ReleaseLens • Deployment risk", version="2.0", docs_url=None, redoc_url=None
)


@app.get("/docs/oauth2-redirect", include_in_schema=False)
def docs_redirect():
    return get_swagger_ui_oauth2_redirect_html()


@app.get("/docs", include_in_schema=False)
@app.get("/redoc", include_in_schema=False)
def api_reference(request: Request):
    from html import escape

    root = request.scope.get("root_path", "").rstrip("/")
    schema_url = root + app.openapi_url
    if request.url.path.endswith("/redoc"):
        page = get_redoc_html(
            openapi_url=schema_url, title="ReleaseLens | API reference",
            with_google_fonts=False, redoc_favicon_url="data:,",
        )
    else:
        page = get_swagger_ui_html(
            openapi_url=schema_url, title="ReleaseLens | API explorer",
            oauth2_redirect_url=root + app.swagger_ui_oauth2_redirect_url,
            swagger_favicon_url="data:,",
        )
    prefix = escape(root, quote=True)
    banner = f"""
    <header id="lens">
      <a href="{prefix}/">ReleaseLens</a>
      <a href="{prefix}/docs">API explorer</a>
      <a href="{prefix}/redoc">Reference</a>
      <a href="{prefix}/openapi.json">OpenAPI JSON</a>
      <span>Synthetic research model. Keep independent release checks.</span>
    </header>"""
    styles = """
    <style>
      body { margin:0; background:#f3f7fb }
      #lens { display:flex; flex-wrap:wrap; align-items:center; gap:14px 24px;
        background:#0b121e; padding:20px 4%; font:14px/1.5 system-ui;
        border-bottom:3px solid #6ee7da; color:#b6c6da }
      #lens a { color:#f1f6fc; text-decoration:none }
      #lens a:first-child { color:#6ee7da; font-size:21px; font-weight:750 }
      #lens a:hover { text-decoration:underline }
      #lens span { font-size:12px; margin-left:auto }
      #swagger-ui .info { margin:26px 0 }
      #swagger-ui .opblock { border-radius:10px; box-shadow:none }
      #swagger-ui .opblock-get { border-color:#78a4ce; background:#e5eff9 }
      #swagger-ui .opblock-post { border-color:#40968a; background:#def6ef }
      #swagger-ui .opblock-get .opblock-summary-method { background:#275f94 }
      #swagger-ui .opblock-post .opblock-summary-method { background:#11685c }
      redoc .menu-content { background:#e8eff6 }
      redoc .api-content { font-family:system-ui,sans-serif }
    </style>"""
    html = page.body.decode().replace("</head>", styles + "</head>")
    return HTMLResponse(html.replace("<body>", "<body>" + banner))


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
