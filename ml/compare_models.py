"""Compare candidate models using a time-based train/test split and pick the
best one by log loss (a proper scoring rule for probabilistic predictions —
more appropriate here than raw accuracy since we care about calibrated
win/draw/loss probabilities, not just the top class).

Usage:
    python -m ml.compare_models
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, log_loss
from sklearn.pipeline import Pipeline

from ml.config import COMPARISON_RESULTS_PATH, FEATURED_DATASET_PATH
from ml.features import ALL_FEATURES, CLASS_ORDER, TARGET, build_preprocessor
from ml.model_zoo import get_candidate_models

TEST_FRACTION = 0.15
MIN_HISTORY_MATCHES = 3  # drop very early matches with near-zero signal


def load_dataset() -> pd.DataFrame:
    df = pd.read_pickle(FEATURED_DATASET_PATH)
    df = df[
        (df["home_matches_played"] >= MIN_HISTORY_MATCHES)
        & (df["away_matches_played"] >= MIN_HISTORY_MATCHES)
    ].copy()
    df = df.sort_values("date").reset_index(drop=True)
    return df


def time_based_split(df: pd.DataFrame, test_fraction: float = TEST_FRACTION):
    split_idx = int(len(df) * (1 - test_fraction))
    split_date = df.iloc[split_idx]["date"]
    train = df[df["date"] < split_date]
    test = df[df["date"] >= split_date]
    return train, test, split_date


def evaluate_model(name, model, X_train, y_train, X_test, y_test) -> dict:
    pipe = Pipeline([("preprocess", build_preprocessor()), ("model", model)])
    pipe.fit(X_train, y_train)

    proba = pipe.predict_proba(X_test)
    classes = list(pipe.named_steps["model"].classes_)
    # reorder columns to CLASS_ORDER for consistent reporting
    order_idx = [classes.index(c) for c in CLASS_ORDER]
    proba_ordered = proba[:, order_idx]

    preds = pipe.named_steps["model"].classes_[np.argmax(proba, axis=1)]

    acc = accuracy_score(y_test, preds)
    ll = log_loss(y_test, proba, labels=classes)
    f1 = f1_score(y_test, preds, average="macro")

    return {
        "name": name,
        "accuracy": acc,
        "log_loss": ll,
        "f1_macro": f1,
        "n_train": len(X_train),
        "n_test": len(X_test),
    }, pipe


def run_comparison() -> dict:
    df = load_dataset()
    train, test, split_date = time_based_split(df)
    print(f"Time-based split at {split_date.date()} | train={len(train)} test={len(test)}")

    X_train, y_train = train[ALL_FEATURES], train[TARGET]
    X_test, y_test = test[ALL_FEATURES], test[TARGET]

    candidates = get_candidate_models()
    results = []
    for name, model in candidates.items():
        print(f"Training {name} ...")
        metrics, _ = evaluate_model(name, model, X_train, y_train, X_test, y_test)
        print(f"  -> accuracy={metrics['accuracy']:.4f} log_loss={metrics['log_loss']:.4f} f1_macro={metrics['f1_macro']:.4f}")
        results.append(metrics)

    results_sorted = sorted(results, key=lambda r: r["log_loss"])
    best = results_sorted[0]

    output = {
        "split_date": str(split_date.date()),
        "results": results_sorted,
        "best_model": best["name"],
        "selection_metric": "log_loss (lower is better)",
    }
    COMPARISON_RESULTS_PATH.write_text(json.dumps(output, indent=2))
    print(f"\nBest model: {best['name']} (log_loss={best['log_loss']:.4f})")
    print(f"Saved comparison results to {COMPARISON_RESULTS_PATH}")
    return output


if __name__ == "__main__":
    run_comparison()
