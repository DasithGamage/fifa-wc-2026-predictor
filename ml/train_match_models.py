"""Train one XGBoost model per match fixture for a given date.

Each model trains on ALL historical matches where either team participated,
giving it team-specific context vs the global model trained on all 49K rows.

Usage:
    python -m ml.train_match_models 2026-06-18
"""
from __future__ import annotations

import sys

import joblib
import pandas as pd
from sklearn.pipeline import Pipeline

from ml.config import FEATURED_DATASET_PATH, FIXTURES_DIR, MODELS_DIR, RANDOM_STATE
from ml.features import ALL_FEATURES, TARGET, build_preprocessor
from ml.model_zoo import XGBWrapper

MATCH_MODELS_DIR = MODELS_DIR / "matches"


def match_key(home: str, away: str) -> str:
    return f"{home.lower().replace(' ', '_')}_vs_{away.lower().replace(' ', '_')}"


def train_for_matchup(home: str, away: str, df: pd.DataFrame) -> Pipeline:
    mask = (
        (df["home_team"] == home)
        | (df["away_team"] == home)
        | (df["home_team"] == away)
        | (df["away_team"] == away)
    )
    sub = df[mask]
    print(f"  {home} vs {away}: {len(sub)} historical matches")
    if len(sub) < 40:
        print(f"  WARNING: only {len(sub)} rows — using full dataset as fallback")
        sub = df

    pipe = Pipeline([
        ("preprocess", build_preprocessor()),
        ("model", XGBWrapper(random_state=RANDOM_STATE)),
    ])
    pipe.fit(sub[ALL_FEATURES], sub[TARGET])
    return pipe


def train_match_models(date: str) -> None:
    fixtures_path = FIXTURES_DIR / f"{date}.csv"
    if not fixtures_path.exists():
        raise FileNotFoundError(f"No fixtures file: {fixtures_path}")

    df = pd.read_pickle(FEATURED_DATASET_PATH)
    df = df[(df["home_matches_played"] >= 3) & (df["away_matches_played"] >= 3)].copy()

    MATCH_MODELS_DIR.mkdir(parents=True, exist_ok=True)

    fixtures = pd.read_csv(fixtures_path)
    for _, row in fixtures.iterrows():
        home, away = row["home_team"], row["away_team"]
        print(f"\nTraining model: {home} vs {away}")
        pipe = train_for_matchup(home, away, df)
        key = match_key(home, away)
        out = MATCH_MODELS_DIR / f"{key}.joblib"
        joblib.dump(pipe, out)
        print(f"  Saved -> {out.name}")

    print(f"\nAll match models trained for {date}.")


if __name__ == "__main__":
    date_arg = sys.argv[1] if len(sys.argv) > 1 else "2026-06-18"
    train_match_models(date_arg)
