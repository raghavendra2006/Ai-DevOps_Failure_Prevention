"""Offline synthetic evaluation. Only writes JSON to stdout."""

import json

import numpy as np
from sklearn.metrics import brier_score_loss, confusion_matrix, roc_auc_score

from schema import FEATURES
from train import boosted, load_split


def split_releases(path):
    development, test = load_split(path)
    releases = development.release.unique()
    boundary = 3 * len(releases) // 4
    train = development[development.release.isin(releases[:boundary])]
    validation = development[development.release.isin(releases[boundary:])]
    if min(train.failed.nunique(), validation.failed.nunique()) < 2:
        raise ValueError("Training and validation each require both classes")
    return train, validation, test


def select_threshold(labels, scores):
    # Compare exact F1 ratios by cross multiplication. Prefer higher ties.
    positives = int(np.sum(labels))
    best_tp, best_denominator = 0, 1
    threshold = 0.01
    for percent in range(1, 100):
        predicted = scores >= percent / 100
        tp = int(np.sum(labels[predicted]))
        denominator = positives + int(predicted.sum())
        if tp * best_denominator >= best_tp * denominator:
            best_tp, best_denominator = tp, denominator
            threshold = percent / 100
    return threshold, 2 * best_tp / best_denominator


def calibration(labels, scores):
    bins = []
    indices = np.searchsorted(np.arange(1, 10) / 10, scores, side="right")
    ece = 0.0
    for i in range(10):
        mask = indices == i
        if mask.any():
            mean = float(scores[mask].mean())
            rate = float(labels[mask].mean())
            ece += float(mask.mean()) * abs(mean - rate)
            bins.append(dict(lower=i / 10, count=int(mask.sum()),
                             mean_risk=mean, failure_rate=rate))
    return dict(brier=float(brier_score_loss(labels, scores)), ece=ece, bins=bins)


def describe(frame):
    return dict(first=int(frame.release.min()), last=int(frame.release.max()),
                releases=int(frame.release.nunique()), rows=len(frame),
                failures=int(frame.failed.sum()))


def evaluate(path="data.csv"):
    train, validation, test = split_releases(path)
    model = boosted().fit(train[FEATURES], train.failed)
    val_scores = model.predict_proba(validation[FEATURES])[:, 1].astype(float)
    threshold, val_f1 = select_threshold(validation.failed.to_numpy(), val_scores)
    scores = model.predict_proba(test[FEATURES])[:, 1].astype(float)
    labels = test.failed.to_numpy()
    tn, fp, fn, tp = map(int, confusion_matrix(labels, scores >= threshold).ravel())
    return dict(
        train=describe(train),
        validation=dict(**describe(validation), threshold=threshold, f1=val_f1),
        test=dict(
            **describe(test), tn=tn, fp=fp, fn=fn, tp=tp,
            precision=tp / (tp + fp) if tp + fp else 0.0,
            recall=tp / (tp + fn), f1=2 * tp / (2 * tp + fp + fn),
            roc_auc=float(roc_auc_score(labels, scores)),
            calibration=calibration(labels, scores),
        ),
    )


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2, allow_nan=False))
