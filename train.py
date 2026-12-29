"""Train and evaluate on whole releases held out in chronological order."""

import json

import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from analysis import summarize
from schema import FEATURES, SOURCES, Service


def load_split(path):
    data = pd.read_csv(path)
    required = ["release", "name", *FEATURES, "failed"]
    if data[required].isna().any().any() or data.duplicated(["release", "name"]).any():
        raise ValueError("Incomplete or duplicate service rows")
    if (
        not pd.api.types.is_integer_dtype(data.release)
        or not data.failed.isin([0, 1]).all()
    ):
        raise ValueError("Expected integer release order and binary outcomes")
    if "status" in data and (
        not data.status.isin([200, 500, 503]).all()
        or not (data.failed == (data.status >= 500)).all()
    ):
        raise ValueError("Readiness label does not match HTTP outcome")
    for row in data[["name", *FEATURES]].to_dict(orient="records"):
        Service.model_validate(row)
    data = data.sort_values(["release", "name"]).reset_index(drop=True)
    releases = data.release.unique()
    cutoff = releases[int(0.8 * len(releases))]
    train, test = data[data.release < cutoff], data[data.release >= cutoff]
    if min(train.failed.nunique(), test.failed.nunique()) < 2:
        raise ValueError("Both classes required in both chronological partitions")
    return train, test


def boosted():
    return XGBClassifier(
        n_estimators=85, max_depth=3, learning_rate=0.075, n_jobs=2, random_state=17
    )


def train():
    training, test = load_split("data.csv")
    y, actual = training.failed, test.failed
    models = {
        "XGBoost": boosted(),
        "Random forest": RandomForestClassifier(
            n_estimators=160, min_samples_leaf=5, random_state=17
        ),
        "Logistic regression": make_pipeline(StandardScaler(), LogisticRegression()),
        "Neural network": make_pipeline(
            StandardScaler(),
            MLPClassifier(
                hidden_layer_sizes=(32, 16),
                early_stopping=True,
                random_state=17,
                max_iter=400,
            ),
        ),
    }
    metrics = []
    experiments = [(name, model, FEATURES) for name, model in models.items()]
    experiments.extend(
        (name + " only", boosted(), fields) for name, fields in SOURCES.items()
    )
    for name, model, fields in experiments:
        model.fit(training[fields], y)
        scores = model.predict_proba(test[fields])[:, 1]
        if name == "XGBoost":
            held = test[["release", "name", "failed"]].assign(risk=scores.astype(float))
            held.to_csv("holdout.csv", index=False)
            with open("summary.json", "w") as out:
                json.dump(summarize(held, len(training)), out, indent=2)
        predicted = scores >= 0.5
        tn, fp, fn, tp = map(int, confusion_matrix(actual, predicted).ravel())
        metrics.append(
            {
                "model": name,
                "precision": precision_score(actual, predicted, zero_division=0),
                "recall": recall_score(actual, predicted),
                "f1": f1_score(actual, predicted),
                "auc": roc_auc_score(actual, scores),
                "tn": tn,
                "fp": fp,
                "fn": fn,
                "tp": tp,
            }
        )
    models["XGBoost"].save_model("model.json")
    with open("metrics.json", "w") as out:
        json.dump(metrics, out, indent=2)
    print(len(y), "train,", len(actual), "test")
    print(pd.DataFrame(metrics).round(3).to_string(index=False))


if __name__ == "__main__":
    train()
