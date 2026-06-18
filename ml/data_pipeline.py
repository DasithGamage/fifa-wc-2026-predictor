"""Load, clean and feature-engineer the international results dataset.

All engineered features use only information available BEFORE kickoff
(rolling stats, Elo, head-to-head are computed from prior matches only),
so there is no data leakage from the match outcome being predicted.

Usage:
    python -m ml.data_pipeline
"""
from __future__ import annotations

from collections import defaultdict, deque

import joblib
import numpy as np
import pandas as pd

from ml.config import (
    FEATURED_DATASET_PATH,
    RAW_RESULTS_PATH,
    ROLLING_WINDOW,
    TEAM_STATE_PATH,
)
from ml.elo import EloEngine

MAJOR_TOURNAMENTS = {
    "FIFA World Cup": "world_cup",
    "FIFA World Cup qualification": "qualifier",
    "UEFA Euro": "continental",
    "Copa América": "continental",
    "African Cup of Nations": "continental",
    "AFC Asian Cup": "continental",
    "CONCACAF": "continental",
    "Confederations Cup": "confed_cup",
    "Friendly": "friendly",
}


def _tournament_group(name: str) -> str:
    name = str(name)
    for key, group in MAJOR_TOURNAMENTS.items():
        if key.lower() in name.lower():
            return group
    return "other"


def load_raw_results() -> pd.DataFrame:
    if not RAW_RESULTS_PATH.exists():
        raise FileNotFoundError(
            f"{RAW_RESULTS_PATH} not found. Run `python -m ml.update_data` first."
        )
    df = pd.read_csv(RAW_RESULTS_PATH)
    return df


def clean_results(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date", "home_team", "away_team", "home_score", "away_score"])
    df["home_score"] = df["home_score"].astype(int)
    df["away_score"] = df["away_score"].astype(int)
    df["neutral"] = df.get("neutral", False).astype(bool)
    df["tournament"] = df["tournament"].fillna("Friendly")
    df["tournament_group"] = df["tournament"].apply(_tournament_group)
    df = df.sort_values("date").reset_index(drop=True)
    return df


def _result_label(home_goals: int, away_goals: int) -> str:
    if home_goals > away_goals:
        return "home_win"
    if home_goals < away_goals:
        return "away_win"
    return "draw"


def _points(goals_for: int, goals_against: int) -> int:
    if goals_for > goals_against:
        return 3
    if goals_for == goals_against:
        return 1
    return 0


def build_features(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Single chronological pass building pre-match features for every team.

    Returns the engineered dataframe plus the final team-state dict, which
    can be persisted and reused later to compute features for upcoming
    (not-yet-played) fixtures without recomputing the whole history.
    """
    elo = EloEngine()

    # team -> deque of recent (points, goals_for, goals_against)
    history: dict[str, deque] = defaultdict(lambda: deque(maxlen=ROLLING_WINDOW))
    last_played: dict[str, pd.Timestamp] = {}
    h2h: dict[tuple[str, str], deque] = defaultdict(lambda: deque(maxlen=ROLLING_WINDOW))

    rows = []
    for r in df.itertuples(index=False):
        home, away = r.home_team, r.away_team
        date = r.date

        home_hist = history[home]
        away_hist = history[away]

        home_form_pts = float(np.mean([h[0] for h in home_hist])) if home_hist else 1.0
        away_form_pts = float(np.mean([h[0] for h in away_hist])) if away_hist else 1.0
        home_avg_gf = float(np.mean([h[1] for h in home_hist])) if home_hist else 1.0
        home_avg_ga = float(np.mean([h[2] for h in home_hist])) if home_hist else 1.0
        away_avg_gf = float(np.mean([h[1] for h in away_hist])) if away_hist else 1.0
        away_avg_ga = float(np.mean([h[2] for h in away_hist])) if away_hist else 1.0

        home_matches_played = len(home_hist)
        away_matches_played = len(away_hist)

        home_rest_days = (date - last_played[home]).days if home in last_played else 365
        away_rest_days = (date - last_played[away]).days if away in last_played else 365

        key = tuple(sorted((home, away)))
        h2h_games = h2h[key]
        if h2h_games:
            home_h2h_winrate = float(
                np.mean([1.0 if winner == home else (0.5 if winner == "draw" else 0.0)
                         for winner in h2h_games])
            )
        else:
            home_h2h_winrate = 0.5
        h2h_count = len(h2h_games)

        home_elo, away_elo = elo.get(home), elo.get(away)

        rows.append({
            "date": date,
            "home_team": home,
            "away_team": away,
            "tournament": r.tournament,
            "tournament_group": r.tournament_group,
            "neutral": bool(r.neutral),
            "home_form_pts": home_form_pts,
            "away_form_pts": away_form_pts,
            "home_avg_goals_for": home_avg_gf,
            "home_avg_goals_against": home_avg_ga,
            "away_avg_goals_for": away_avg_gf,
            "away_avg_goals_against": away_avg_ga,
            "home_matches_played": home_matches_played,
            "away_matches_played": away_matches_played,
            "home_rest_days": min(home_rest_days, 365),
            "away_rest_days": min(away_rest_days, 365),
            "home_h2h_winrate": home_h2h_winrate,
            "h2h_count": h2h_count,
            "home_elo": home_elo,
            "away_elo": away_elo,
            "elo_diff": home_elo - away_elo,
            "home_score": r.home_score,
            "away_score": r.away_score,
            "result": _result_label(r.home_score, r.away_score),
        })

        # ---- update post-match state (used only for FUTURE matches) ----
        home_hist.append((_points(r.home_score, r.away_score), r.home_score, r.away_score))
        away_hist.append((_points(r.away_score, r.home_score), r.away_score, r.home_score))
        last_played[home] = date
        last_played[away] = date

        if r.home_score > r.away_score:
            winner = home
        elif r.away_score > r.home_score:
            winner = away
        else:
            winner = "draw"
        h2h_games.append(winner)

        elo.update_match(home, away, r.home_score, r.away_score, bool(r.neutral), r.tournament)

    state = {
        "elo_ratings": elo.ratings,
        "history": dict(history),
        "last_played": last_played,
        "h2h": dict(h2h),
    }
    return pd.DataFrame(rows), state


def compute_fixture_features(
    home: str,
    away: str,
    date: pd.Timestamp,
    tournament: str,
    neutral: bool,
    state: dict,
) -> dict:
    """Compute pre-match features for a single upcoming fixture using a
    previously-saved team state (no leakage: state only reflects matches
    played strictly before `date`)."""
    history = state["history"]
    last_played = state["last_played"]
    h2h = state["h2h"]
    elo_ratings = state["elo_ratings"]

    home_hist = history.get(home, deque(maxlen=ROLLING_WINDOW))
    away_hist = history.get(away, deque(maxlen=ROLLING_WINDOW))

    home_form_pts = float(np.mean([h[0] for h in home_hist])) if home_hist else 1.0
    away_form_pts = float(np.mean([h[0] for h in away_hist])) if away_hist else 1.0
    home_avg_gf = float(np.mean([h[1] for h in home_hist])) if home_hist else 1.0
    home_avg_ga = float(np.mean([h[2] for h in home_hist])) if home_hist else 1.0
    away_avg_gf = float(np.mean([h[1] for h in away_hist])) if away_hist else 1.0
    away_avg_ga = float(np.mean([h[2] for h in away_hist])) if away_hist else 1.0

    home_rest_days = (date - last_played[home]).days if home in last_played else 365
    away_rest_days = (date - last_played[away]).days if away in last_played else 365

    key = tuple(sorted((home, away)))
    h2h_games = h2h.get(key, deque(maxlen=ROLLING_WINDOW))
    if h2h_games:
        home_h2h_winrate = float(
            np.mean([1.0 if w == home else (0.5 if w == "draw" else 0.0) for w in h2h_games])
        )
    else:
        home_h2h_winrate = 0.5

    home_elo = elo_ratings.get(home, 1500.0)
    away_elo = elo_ratings.get(away, 1500.0)

    return {
        "date": date,
        "home_team": home,
        "away_team": away,
        "tournament": tournament,
        "tournament_group": _tournament_group(tournament),
        "neutral": bool(neutral),
        "home_form_pts": home_form_pts,
        "away_form_pts": away_form_pts,
        "home_avg_goals_for": home_avg_gf,
        "home_avg_goals_against": home_avg_ga,
        "away_avg_goals_for": away_avg_gf,
        "away_avg_goals_against": away_avg_ga,
        "home_matches_played": len(home_hist),
        "away_matches_played": len(away_hist),
        "home_rest_days": min(home_rest_days, 365),
        "away_rest_days": min(away_rest_days, 365),
        "home_h2h_winrate": home_h2h_winrate,
        "h2h_count": len(h2h_games),
        "home_elo": home_elo,
        "away_elo": away_elo,
        "elo_diff": home_elo - away_elo,
    }


def run_pipeline() -> pd.DataFrame:
    raw = load_raw_results()
    cleaned = clean_results(raw)
    featured, state = build_features(cleaned)
    featured.to_pickle(FEATURED_DATASET_PATH)
    joblib.dump(state, TEAM_STATE_PATH)
    print(f"Saved {len(featured):,} feature rows to {FEATURED_DATASET_PATH}")
    print(f"Saved team state to {TEAM_STATE_PATH}")
    return featured


if __name__ == "__main__":
    run_pipeline()
