# Phase 1 • Architecture and implementation sequence

ReleaseLens answers a question before deployment. Given one snapshot for each candidate, which service deserves review first, why, and what action should the operator consider?

```mermaid
flowchart TD
  G[Git diff and prior author commits] --> C[Collector]
  J[Jenkins build history] --> C
  T[Terraform plan JSON] --> C
  K[Kubernetes pods and events] --> C
  P[Prometheus range queries] --> C
  C --> S[Validated service snapshots]
  H[Public Flask commit history] --> L[Local fault injection lab]
  L --> F[Same feature extractors for operational fixtures]
  F --> D[Training rows with observed readiness labels]
  L --> R[Three local readiness services]
  R --> D
  D --> M[Chronological split and ten comparisons]
  M --> X[Saved XGBoost model]
  M --> V[Metrics and held-out predictions]
  S --> A[FastAPI scoring]
  X --> A
  A --> B[Ranking, TreeSHAP, class confidence and policy]
  B --> U[React dashboard or CI client]
  V --> U
```

## Repository map

| Path | Responsibility |
|---|---|
| collectors/__main__.py, example.json | Read live sources and parse payloads using a private configuration |
| lab.py | Derive Git features, replay source fixtures, start services, inject faults and probe readiness |
| schema.py | Shared feature order, typed validation, source groups and release policy |
| data.csv, examples/ | Reproducible observations, snapshots and example predictions |
| train.py, analysis.py | Fit models, evaluate on later releases, audit saved predictions and policy bands |
| model.json, metrics.json, summary.json, holdout.csv | Portable inference model and machine-readable evidence |
| app.py, demo.json | FastAPI inference, explanations, evaluation endpoints and example workload |
| ui/main.jsx, ui/style.css | Import, rank, edit, explain and compare |
| test_app.py, collectors/test_collect.py, test_lab.py | API, collector and experiment regression tests |
| requirements.txt, Dockerfile | Local training environment and isolated serving image |
| docs/, README.md, LAB.md | Engineering guide, demonstration and data provenance |

## Build sequence and acceptance checks

1. Freeze a public Git revision. Count prior author contributions before each change. Keep identities out of exported data.
2. Normalize six sources to a service vector. Reject missing samples and malformed data. Test positive and negative resource trends.
3. Record features before each trial. Send a real HTTP readiness request after injecting candidate faults. Keep labels out of the input vector.
4. Split by release order. Fit four fused estimators and six individual source controls. Save predictions, counts and the deployment model.
5. Validate JSON, apply the saved model and compute signed TreeSHAP values. Check that their sum plus the base reconstructs each prediction. Rank by risk, then service name to resolve ties.
6. Display editable snapshots and comparative results. Run unit, browser and Docker checks, including a replay of a held-out release.
7. Bundle the tested source, data, outputs, report, screenshots and presentation material. Keep personal academic details outside the public repository.

## Boundaries

The local lab and real collector are separate input paths. No external accounts are required for the lab. Live collection runs on a trusted workstation with read access. The inference server accepts numeric snapshots and names only. It cannot run user-supplied shell commands, fetch arbitrary URLs or deploy a revision. The operator decides whether to act. Use one process per model version and restart after retraining.
