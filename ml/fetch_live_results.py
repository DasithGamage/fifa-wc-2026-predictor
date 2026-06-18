"""Fetch live / final match results from ESPN public API and patch predictions JSON.

ESPN's unofficial scoreboard API requires no API key and covers FIFA World Cup.
Endpoint: https://site.api.espn.com/apis/site/v2/sports/soccer/fifa.world/scoreboard

Early UTC kickoff matches (00:30–06:30 UTC) appear under the *previous* date on ESPN
because ESPN uses US local time. To handle this, we query date-1, date, and date+1.

Usage:
    python -m ml.fetch_live_results 2026-06-17
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import requests

from ml.config import PREDICTIONS_DIR

ESPN_URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/fifa.world/scoreboard"

# ESPN display names -> our dataset team names
ESPN_NAME_MAP: dict[str, str] = {
    "Congo DR": "DR Congo",
    "Democratic Republic of Congo": "DR Congo",
    "Czechia": "Czech Republic",
    "Republic of Ireland": "Ireland",
    "Korea Republic": "South Korea",
    "Iran": "IR Iran",
    "USA": "United States",
    "Bosnia and Herzegovina": "Bosnia-Herzegovina",
    "North Macedonia": "Macedonia",
    "Ivory Coast": "Côte d'Ivoire",
    "Cote d'Ivoire": "Côte d'Ivoire",
}


def _normalize(name: str) -> str:
    return ESPN_NAME_MAP.get(name, name)


def _parse_events(data: dict) -> dict[tuple[str, str], dict]:
    """Extract completed matches from an ESPN scoreboard response."""
    results: dict[tuple[str, str], dict] = {}
    for event in data.get("events", []):
        comps = event.get("competitions", [])
        if not comps:
            continue
        comp = comps[0]
        status = comp.get("status", {}).get("type", {})
        completed = status.get("completed", False) or status.get("name", "").upper() in (
            "STATUS_FULL_TIME", "STATUS_FT", "STATUS_FINAL", "POST"
        )
        if not completed:
            continue
        competitors = comp.get("competitors", [])
        home_c = next((c for c in competitors if c.get("homeAway") == "home"), None)
        away_c = next((c for c in competitors if c.get("homeAway") == "away"), None)
        if not home_c or not away_c:
            continue
        try:
            hs = int(home_c["score"])
            as_ = int(away_c["score"])
        except (KeyError, ValueError, TypeError):
            continue
        home_name = _normalize(home_c["team"]["displayName"])
        away_name = _normalize(away_c["team"]["displayName"])
        results[(home_name, away_name)] = {
            "home_score": hs,
            "away_score": as_,
            "actual_result": "home_win" if hs > as_ else ("away_win" if as_ > hs else "draw"),
        }
    return results


def fetch_espn_results(date_str: str) -> dict[tuple[str, str], dict]:
    """Query ESPN for date-1, date, and date+1 (ESPN uses US local time, early UTC games shift back).
    Returns {(home, away): {home_score, away_score, actual_result}}.
    """
    dt = datetime.strptime(date_str, "%Y-%m-%d")
    results: dict[tuple[str, str], dict] = {}

    for delta in (-1, 0, 1):
        compact = (dt + timedelta(days=delta)).strftime("%Y%m%d")
        try:
            resp = requests.get(ESPN_URL, params={"dates": compact}, timeout=12)
            resp.raise_for_status()
            results.update(_parse_events(resp.json()))
        except Exception as e:
            print(f"[fetch_live_results] ESPN request for {compact} failed: {e}")

    return results


def _fuzzy_match(name: str, candidates: list[str]) -> str | None:
    norm = name.lower()
    for c in candidates:
        if c.lower() == norm or norm in c.lower() or c.lower() in norm:
            return c
    return None


def patch_predictions(date_str: str) -> int:
    """Fetch ESPN results and update the predictions JSON. Returns number of matches patched."""
    pred_path = PREDICTIONS_DIR / f"{date_str}.json"
    if not pred_path.exists():
        print(f"[fetch_live_results] No predictions file for {date_str}, skipping.")
        return 0

    espn = fetch_espn_results(date_str)
    if not espn:
        print("[fetch_live_results] No completed results from ESPN.")
        return 0

    espn_homes = list({k[0] for k in espn})
    espn_aways = list({k[1] for k in espn})

    payload = json.loads(pred_path.read_text())
    patched = 0

    for match in payload["matches"]:
        home = match["home_team"]
        away = match["away_team"]

        result = espn.get((home, away))

        if result is None:
            # Try fuzzy name matching (e.g. "DR Congo" vs "Congo DR")
            h2 = _fuzzy_match(home, espn_homes)
            a2 = _fuzzy_match(away, espn_aways)
            if h2 and a2:
                result = espn.get((h2, a2))

        if result:
            match["actual_home_score"] = result["home_score"]
            match["actual_away_score"] = result["away_score"]
            match["actual_result"] = result["actual_result"]
            patched += 1
            print(f"  {home} {result['home_score']}-{result['away_score']} {away} -> {result['actual_result']}")
        else:
            # Clear stale test data if ESPN has no result (match not played yet)
            if match.get("actual_result") is not None and match.get("actual_home_score") is not None:
                pass  # keep existing data if ESPN just hasn't updated yet

    pred_path.write_text(json.dumps(payload, indent=2))
    print(f"[fetch_live_results] Patched {patched}/{len(payload['matches'])} matches -> predictions/{date_str}.json")
    return patched


if __name__ == "__main__":
    date_arg = sys.argv[1] if len(sys.argv) > 1 else "2026-06-17"
    patch_predictions(date_arg)
