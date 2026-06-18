"""Feature/column definitions shared between training and inference.

Design note — one multiclass model vs three binary models:
We use a SINGLE multiclass classifier (classes: home_win / draw / away_win)
rather than three independent binary one-vs-rest models. Reasons:
  1. The three outcomes are mutually exclusive and exhaustive, so a single
     softmax/multinomial model naturally yields probabilities that sum to 1.
     Three independently-trained binary models would need post-hoc
     renormalization and can disagree (e.g. all three saying <33%).
  2. Multiclass models share statistical strength across classes from the
     same feature set, which matters here because "draw" is a minority,
     low-signal class that benefits from being regularized jointly with the
     other two rather than learned in isolation.
  3. Simpler to maintain: one model, one pipeline, one set of metrics.
"""
from __future__ import annotations

NUMERIC_FEATURES = [
    "home_form_pts",
    "away_form_pts",
    "home_avg_goals_for",
    "home_avg_goals_against",
    "away_avg_goals_for",
    "away_avg_goals_against",
    "home_matches_played",
    "away_matches_played",
    "home_rest_days",
    "away_rest_days",
    "home_h2h_winrate",
    "h2h_count",
    "home_elo",
    "away_elo",
    "elo_diff",
]

CATEGORICAL_FEATURES = ["tournament_group", "neutral"]

ALL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
TARGET = "result"
CLASS_ORDER = ["away_win", "draw", "home_win"]


def build_preprocessor():
    from sklearn.compose import ColumnTransformer
    from sklearn.preprocessing import OneHotEncoder, StandardScaler

    return ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), NUMERIC_FEATURES),
            ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
        ]
    )
