"""FastAPI backend serving prediction data to the frontend."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.app.country_codes import iso2_for

ROOT = Path(__file__).resolve().parent.parent.parent
PREDICTIONS_DIR = ROOT / "predictions"
COMPARISON_PATH = ROOT / "models" / "model_comparison.json"
META_PATH = ROOT / "models" / "model_meta.json"

app = FastAPI(title="FIFA World Cup 2026 Predictions API", version="2.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def _enrich(match: dict) -> dict:
    return {
        **match,
        "home_team_flag": iso2_for(match["home_team"]),
        "away_team_flag": iso2_for(match["away_team"]),
    }


def _load_predictions(date: str) -> dict:
    path = PREDICTIONS_DIR / f"{date}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"No predictions for {date}. Click Refresh to generate.")
    payload = json.loads(path.read_text())
    payload["matches"] = [_enrich(m) for m in payload["matches"]]
    return payload


def _run_steps(steps: list[tuple[str, list]]) -> None:
    for label, cmd in steps:
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=300)
        if r.returncode != 0:
            raise HTTPException(status_code=500, detail=f"{label} failed:\n{r.stderr[-2000:]}")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/dates")
def list_dates():
    fixtures_dir = ROOT / "fixtures"
    dates = sorted(f.stem for f in fixtures_dir.glob("????-??-??.csv"))
    return {"dates": dates}


@app.get("/api/predictions/{date}")
def predictions_for_date(date: str):
    return _load_predictions(date)


def _has_any_results(date: str) -> bool:
    """Return True if any match on this date already has an actual result recorded."""
    path = PREDICTIONS_DIR / f"{date}.json"
    if not path.exists():
        return False
    payload = json.loads(path.read_text())
    return any(m.get("actual_result") is not None for m in payload.get("matches", []))


@app.post("/api/predictions/{date}/refresh")
def refresh_for_date(date: str):
    """Refresh predictions for a date.

    If any match already has a recorded result, skip retraining — only fetch
    live scores from ESPN. This preserves the original ML predictions so the
    correct/incorrect verdict stays meaningful.
    """
    if _has_any_results(date):
        # Matches in progress or finished — only update scores, never retrain
        _run_steps([
            ("Fetching live scores", [sys.executable, "-m", "ml.fetch_live_results", date]),
        ])
    else:
        # Pre-match — full pipeline
        _run_steps([
            ("Downloading latest results", [sys.executable, "-m", "ml.update_data"]),
            ("Rebuilding team state",      [sys.executable, "-m", "ml.data_pipeline"]),
            ("Training per-match models",  [sys.executable, "-m", "ml.train_match_models", date]),
            ("Exporting predictions",      [sys.executable, "-m", "ml.export_predictions_date", date]),
            ("Fetching live scores",       [sys.executable, "-m", "ml.fetch_live_results", date]),
        ])
    return _load_predictions(date)


@app.get("/api/models/comparison")
def models_comparison():
    if not COMPARISON_PATH.exists():
        raise HTTPException(status_code=404, detail="No comparison results.")
    return json.loads(COMPARISON_PATH.read_text())


@app.get("/api/models/meta")
def model_meta():
    if not META_PATH.exists():
        raise HTTPException(status_code=404, detail="No model metadata.")
    return json.loads(META_PATH.read_text())
