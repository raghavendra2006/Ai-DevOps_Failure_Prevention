"""Measure ranking quality and policy outcomes on the held-out releases."""
import pandas as pd
from xgboost import XGBClassifier
from app import action

model = XGBClassifier(n_jobs=2)
model.load_model("model.json")
test = pd.read_csv("data.csv").query("release > 640").copy()
test["risk"] = model.predict_proba(test[model.get_booster().feature_names])[:, 1]
groups = test.groupby("release")
top = test.loc[groups.risk.idxmax()]
affected = groups.failed.max().sum()
print("Top service failed / releases with any failure:", top.failed.sum(), "/", affected)
print("Uniform random expected hits:", groups.failed.mean().sum())
print(test.groupby(test.risk.map(action)).failed.agg(["size", "sum", "mean"]))
