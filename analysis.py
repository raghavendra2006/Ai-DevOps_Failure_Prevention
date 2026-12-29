"""Audit ranking and operator decisions from held-out probability estimates."""

import json

import pandas as pd

from schema import action


def summarize(test, train_rows):
    groups = test.groupby("release")
    ordered = test.sort_values(
        ["release", "risk", "name"], ascending=[True, False, True]
    )
    top = ordered.drop_duplicates("release")
    summary = {
        "training_rows": train_rows,
        "test_rows": len(test),
        "first_test_release": int(test.release.min()),
        "last_test_release": int(test.release.max()),
        "test_failures": int(test.failed.sum()),
        "test_releases": len(top),
        "affected": int(groups.failed.max().sum()),
        "top_hits": int(top.failed.sum()),
        "random_expected": float(groups.failed.mean().sum()),
        "policy": {},
    }
    for label, frame in test.groupby(test.risk.map(action)):
        summary["policy"][label] = {
            "candidates": len(frame),
            "failures": int(frame.failed.sum()),
        }
    return summary


if __name__ == "__main__":
    from xgboost import XGBClassifier

    from train import load_split

    train, test = load_split("data.csv")
    model = XGBClassifier(n_jobs=2)
    model.load_model("model.json")
    test = test[["release", "name", "failed"]].assign(
        risk=model.predict_proba(test[model.get_booster().feature_names])[:, 1]
    )
    stored = pd.read_csv("holdout.csv")
    pd.testing.assert_frame_equal(
        test.reset_index(drop=True), stored, check_dtype=False, atol=1e-7, rtol=1e-7
    )
    summary = summarize(test, len(train))
    with open("summary.json") as f:
        original = json.load(f)
    if summary != original:
        raise ValueError("Summary does not match the saved model and data")
    print(json.dumps(summary, indent=2))
