"""Predict outcomes for a set of fixtures (e.g. today's matches).

Usage:
    python -m ml.predict                      # uses fixtures/today_matches.csv
    python -m ml.predict --fixtures path.csv
"""
from __future__ import annotations

import argparse
import json

import joblib
import pandas as pd

from ml.config import MODEL_META_PATH, MODEL_PATH, TEAM_STATE_PATH, TODAY_FIXTURES_PATH
from ml.data_pipeline import compute_fixture_features
from ml.features import ALL_FEATURES, CLASS_ORDER

CONFIDENCE_BANDS = [
    (0.60, "high"),
    (0.45, "medium"),
]


def confidence_band(top_prob: float) -> str:
    for threshold, label in CONFIDENCE_BANDS:
        if top_prob >= threshold:
            return label
    return "low"


def load_fixtures(path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"])
    if "neutral" not in df.columns:
        df["neutral"] = False
    df["neutral"] = df["neutral"].astype(bool)
    if "tournament" not in df.columns:
        df["tournament"] = "Friendly"
    return df


def predict_fixtures(fixtures_path=TODAY_FIXTURES_PATH) -> list[dict]:
    if not MODEL_PATH.exists():
        raise FileNotFoundError("No trained model found. Run `python -m ml.train` first.")

    pipe = joblib.load(MODEL_PATH)
    state = joblib.load(TEAM_STATE_PATH)
    meta = json.loads(MODEL_META_PATH.read_text()) if MODEL_META_PATH.exists() else {}

    fixtures = load_fixtures(fixtures_path)

    feature_rows = []
    kickoff_times = []
    for r in fixtures.itertuples(index=False):
        feature_rows.append(
            compute_fixture_features(
                home=r.home_team,
                away=r.away_team,
                date=r.date,
                tournament=r.tournament,
                neutral=r.neutral,
                state=state,
            )
        )
        kickoff_times.append(getattr(r, "kickoff_time", None))
    feature_df = pd.DataFrame(feature_rows)

    proba = pipe.predict_proba(feature_df[ALL_FEATURES])
    model_classes = list(pipe.named_steps["model"].classes_)

    results = []
    for i, row in feature_df.iterrows():
        class_probs = {cls: float(proba[i][model_classes.index(cls)]) for cls in CLASS_ORDER}
        top_class = max(class_probs, key=class_probs.get)
        predicted_result = {
            "home_win": "home_win",
            "away_win": "away_win",
            "draw": "draw",
        }[top_class]

        results.append({
            "date": str(row["date"].date()),
            "kickoff_time": kickoff_times[i],
            "home_team": row["home_team"],
            "away_team": row["away_team"],
            "tournament": row["tournament"],
            "neutral": bool(row["neutral"]),
            "home_win_prob": round(class_probs["home_win"], 4),
            "draw_prob": round(class_probs["draw"], 4),
            "away_win_prob": round(class_probs["away_win"], 4),
            "predicted_result": predicted_result,
            "confidence": confidence_band(class_probs[top_class]),
            "confidence_score": round(class_probs[top_class], 4),
            "home_elo": round(row["home_elo"], 1),
            "away_elo": round(row["away_elo"], 1),
            "model_name": meta.get("model_name", "unknown"),
        })

    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures", default=str(TODAY_FIXTURES_PATH))
    args = parser.parse_args()

    preds = predict_fixtures(args.fixtures)
    print(json.dumps(preds, indent=2))
