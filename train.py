"""Train and evaluate on whole releases held out in chronological order."""
import json
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_score, recall_score, f1_score, roc_auc_score, confusion_matrix
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

SOURCES = {"Git": ["churn", "files"], "Developer": ["experience"],
           "Jenkins": ["fail_rate"], "Terraform": ["changes"],
           "Kubernetes": ["restarts"], "Prometheus": ["cpu", "memory"]}
FEATURES = sum(SOURCES.values(), [])


def boosted():
    return XGBClassifier(n_estimators=85, max_depth=3, learning_rate=.075,
                         n_jobs=2, random_state=17)


def train():
    data = pd.read_csv("data.csv")
    releases = data.release.unique()
    cutoff = releases[int(.8 * len(releases))]
    before = data.release < cutoff
    y, actual = data.failed[before], data.failed[~before]
    models = {
        "XGBoost": boosted(),
        "Random forest": RandomForestClassifier(n_estimators=160, min_samples_leaf=5, random_state=17),
        "Logistic regression": make_pipeline(StandardScaler(), LogisticRegression()),
        "Neural network": make_pipeline(StandardScaler(), MLPClassifier(
            hidden_layer_sizes=(32, 16), early_stopping=True, random_state=17, max_iter=400))
    }
    metrics = []
    experiments = [(name, model, FEATURES) for name, model in models.items()]
    experiments.extend((name+" only", boosted(), fields) for name, fields in SOURCES.items())
    for name, model, fields in experiments:
        model.fit(data.loc[before, fields], y)
        scores = model.predict_proba(data.loc[~before, fields])[:, 1]
        predicted = scores >= .5
        tn, fp, fn, tp = map(int, confusion_matrix(actual, predicted).ravel())
        metrics.append(dict(model=name, precision=precision_score(actual, predicted, zero_division=0),
                            recall=recall_score(actual, predicted), f1=f1_score(actual, predicted),
                            auc=roc_auc_score(actual, scores), tn=tn, fp=fp, fn=fn, tp=tp))
    models["XGBoost"].save_model("model.json")
    with open("metrics.json", "w") as out:
        json.dump(metrics, out, indent=2)
    print(len(y), "train,", len(actual), "test")
    print(pd.DataFrame(metrics).round(3).to_string(index=False))


if __name__ == "__main__":
    train()
