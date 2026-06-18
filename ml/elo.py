"""Elo rating engine for international football teams.

Ratings are updated match-by-match in chronological order. For every match
we record the PRE-match ratings of both teams as features (no leakage),
then update the ratings using the actual result.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from ml.config import ELO_HOME_ADV, ELO_INITIAL, ELO_K

TOURNAMENT_WEIGHT = {
    "FIFA World Cup": 1.5,
    "FIFA World Cup qualification": 1.2,
    "Friendly": 0.8,
}
DEFAULT_WEIGHT = 1.0


def _weight_for(tournament: str) -> float:
    for key, w in TOURNAMENT_WEIGHT.items():
        if key.lower() in str(tournament).lower():
            return w
    return DEFAULT_WEIGHT


@dataclass
class EloEngine:
    ratings: dict = field(default_factory=dict)

    def get(self, team: str) -> float:
        return self.ratings.get(team, ELO_INITIAL)

    def expected_score(self, rating_a: float, rating_b: float) -> float:
        return 1.0 / (1.0 + 10 ** ((rating_b - rating_a) / 400.0))

    def update_match(
        self,
        home: str,
        away: str,
        home_goals: int,
        away_goals: int,
        neutral: bool,
        tournament: str,
    ) -> tuple[float, float]:
        """Returns (pre_match_home_elo, pre_match_away_elo) and updates state."""
        home_elo = self.get(home)
        away_elo = self.get(away)

        adj_home_elo = home_elo + (0 if neutral else ELO_HOME_ADV)
        exp_home = self.expected_score(adj_home_elo, away_elo)

        if home_goals > away_goals:
            actual_home = 1.0
        elif home_goals < away_goals:
            actual_home = 0.0
        else:
            actual_home = 0.5

        goal_diff = abs(home_goals - away_goals)
        margin_mult = math.log(goal_diff + 1) + 1
        weight = _weight_for(tournament) * margin_mult

        delta = ELO_K * weight * (actual_home - exp_home)
        self.ratings[home] = home_elo + delta
        self.ratings[away] = away_elo - delta

        return home_elo, away_elo
