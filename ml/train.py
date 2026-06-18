"""Train and persist the production model.

Reads model_comparison.json (produced by `python -m ml.compare_models`) to
know which model type won the time-based validation, then refits that model
on the FULL historical dataset (so it has the most up-to-date team
strengths) and saves the fitted pipeline + metadata for the prediction
scripts and API to consume.

Usage:
    python -m ml.train                  # uses best model from comparison
    python -m ml.train --model xgboost  # force a specific candidate
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

import joblib
import pandas as pd
from sklearn.metrics import accuracy_score, log_loss
from sklearn.pipeline import Pipeline

from ml.compare_models import MIN_HISTORY_MATCHES, time_based_split
from ml.config import (
    COMPARISON_RESULTS_PATH,
    FEATURED_DATASET_PATH,
    MODEL_META_PATH,
    MODEL_PATH,
)
from ml.features import ALL_FEATURES, TARGET, build_preprocessor
from ml.model_zoo import get_candidate_models


def pick_model_name(explicit: str | None) -> str:
    if explicit:
        return explicit
    if COMPARISON_RESULTS_PATH.exists():
        comparison = json.loads(COMPARISON_RESULTS_PATH.read_text())
        return comparison["best_model"]
    return "hist_gradient_boosting"


def train(model_name: str | None = None) -> None:
    df = pd.read_pickle(FEATURED_DATASET_PATH)
    df = df[
        (df["home_matches_played"] >= MIN_HISTORY_MATCHES)
        & (df["away_matches_played"] >= MIN_HISTORY_MATCHES)
    ].copy()
    df = df.sort_values("date").reset_index(drop=True)

    chosen = pick_model_name(model_name)
    candidates = get_candidate_models()
    if chosen not in candidates:
        raise ValueError(f"Unknown model '{chosen}'. Options: {list(candidates)}")

    print(f"Selected model: {chosen}")

    # Held-out time-based metrics for the report, then refit on full data.
    train_df, test_df, split_date = time_based_split(df)
    eval_pipe = Pipeline([("preprocess", build_preprocessor()), ("model", candidates[chosen])])
    eval_pipe.fit(train_df[ALL_FEATURES], train_df[TARGET])
    proba = eval_pipe.predict_proba(test_df[ALL_FEATURES])
    classes = list(eval_pipe.named_steps["model"].classes_)
    preds = eval_pipe.named_steps["model"].classes_[proba.argmax(axis=1)]
    holdout_accuracy = accuracy_score(test_df[TARGET], preds)
    holdout_log_loss = log_loss(test_df[TARGET], proba, labels=classes)

    print(f"Holdout (post {split_date.date()}) accuracy={holdout_accuracy:.4f} log_loss={holdout_log_loss:.4f}")

    # Refit fresh model instance on the FULL dataset for production use.
    final_candidates = get_candidate_models()
    final_pipe = Pipeline([("preprocess", build_preprocessor()), ("model", final_candidates[chosen])])
    final_pipe.fit(df[ALL_FEATURES], df[TARGET])

    joblib.dump(final_pipe, MODEL_PATH)

    meta = {
        "model_name": chosen,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "n_training_rows": len(df),
        "feature_columns": ALL_FEATURES,
        "class_order": list(final_pipe.named_steps["model"].classes_),
        "holdout_split_date": str(split_date.date()),
        "holdout_accuracy": holdout_accuracy,
        "holdout_log_loss": holdout_log_loss,
    }
    MODEL_META_PATH.write_text(json.dumps(meta, indent=2))
    print(f"Saved model to {MODEL_PATH}")
    print(f"Saved metadata to {MODEL_META_PATH}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=None, help="Override model selection")
    args = parser.parse_args()
    train(args.model)
