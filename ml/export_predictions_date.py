"""Export predictions for any date, using per-match models when available.

Falls back to the global model if no per-match model exists for a fixture.

Usage:
    python -m ml.export_predictions_date 2026-06-18
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd

from ml.config import (
    FIXTURES_DIR,
    MODEL_META_PATH,
    MODEL_PATH,
    MODELS_DIR,
    PREDICTIONS_DIR,
    RAW_RESULTS_PATH,
    TEAM_STATE_PATH,
)
from ml.data_pipeline import compute_fixture_features
from ml.features import ALL_FEATURES

MATCH_MODELS_DIR = MODELS_DIR / "matches"


def match_key(home: str, away: str) -> str:
    return f"{home.lower().replace(' ', '_')}_vs_{away.lower().replace(' ', '_')}"


def load_model(home: str, away: str):
    key = match_key(home, away)
    path = MATCH_MODELS_DIR / f"{key}.joblib"
    if path.exists():
        return joblib.load(path), key
    return joblib.load(MODEL_PATH), "global"


def export_for_date(date: str) -> dict:
    fixtures_path = FIXTURES_DIR / f"{date}.csv"
    if not fixtures_path.exists():
        raise FileNotFoundError(f"No fixtures file: {fixtures_path}")

    fixtures = pd.read_csv(fixtures_path)
    state = joblib.load(TEAM_STATE_PATH)
    meta = json.loads(MODEL_META_PATH.read_text()) if MODEL_META_PATH.exists() else {}
    ts = pd.Timestamp(date)

    # Load actual results from downloaded dataset (available after matches are played)
    results_lookup: dict[tuple, dict] = {}
    if RAW_RESULTS_PATH.exists():
        try:
            rdf = pd.read_csv(RAW_RESULTS_PATH)
            rdf["date"] = pd.to_datetime(rdf["date"]).dt.date
            target_date = ts.date()
            day_results = rdf[rdf["date"] == target_date]
            for _, rrow in day_results.iterrows():
                key = (str(rrow["home_team"]), str(rrow["away_team"]))
                hs, as_ = int(rrow["home_score"]), int(rrow["away_score"])
                results_lookup[key] = {
                    "home_score": hs,
                    "away_score": as_,
                    "actual_result": "home_win" if hs > as_ else ("away_win" if as_ > hs else "draw"),
                }
        except Exception:
            pass

    predictions = []
    for _, row in fixtures.iterrows():
        home = row["home_team"]
        away = row["away_team"]
        neutral = str(row.get("neutral", "True")).lower() == "true"
        tournament = str(row.get("tournament", "FIFA World Cup"))
        group = str(row.get("group", "")) if pd.notna(row.get("group", "")) else ""

        feat = compute_fixture_features(home, away, ts, tournament, neutral, state)
        feat_df = pd.DataFrame([feat])[ALL_FEATURES]

        model, model_key = load_model(home, away)
        proba = model.predict_proba(feat_df)[0]
        classes = list(model.named_steps["model"].classes_)
        proba_dict = dict(zip(classes, proba))

        home_prob = float(proba_dict.get("home_win", 0))
        draw_prob = float(proba_dict.get("draw", 0))
        away_prob = float(proba_dict.get("away_win", 0))

        best = int(np.argmax([home_prob, draw_prob, away_prob]))
        predicted = ["home_win", "draw", "away_win"][best]
        conf_score = float(max(home_prob, draw_prob, away_prob))
        confidence = "high" if conf_score >= 0.60 else "medium" if conf_score >= 0.50 else "low"

        actual = results_lookup.get((home, away), {})

        predictions.append({
            "date": str(row["date"]),
            "home_team": home,
            "away_team": away,
            "tournament": tournament,
            "kickoff_time": str(row.get("kickoff_time", "")),
            "group": group,
            "neutral": neutral,
            "home_win_prob": round(home_prob, 4),
            "draw_prob": round(draw_prob, 4),
            "away_win_prob": round(away_prob, 4),
            "predicted_result": predicted,
            "confidence": confidence,
            "confidence_score": round(conf_score, 4),
            "home_elo": round(float(feat.get("home_elo", 1500)), 1),
            "away_elo": round(float(feat.get("away_elo", 1500)), 1),
            "model_used": model_key,
            "actual_home_score": actual.get("home_score"),
            "actual_away_score": actual.get("away_score"),
            "actual_result": actual.get("actual_result"),
        })

    out = {
        "date": date,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_name": meta.get("model_name", "xgboost"),
        "count": len(predictions),
        "matches": predictions,
    }
    PREDICTIONS_DIR.mkdir(parents=True, exist_ok=True)
    (PREDICTIONS_DIR / f"{date}.json").write_text(json.dumps(out, indent=2))
    print(f"Exported {len(predictions)} predictions -> predictions/{date}.json")
    return out


if __name__ == "__main__":
    date_arg = sys.argv[1] if len(sys.argv) > 1 else "2026-06-18"
    export_for_date(date_arg)
