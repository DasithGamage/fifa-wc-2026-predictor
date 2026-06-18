"""Shared paths and constants for the ML pipeline."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
MODELS_DIR = ROOT / "models"
PREDICTIONS_DIR = ROOT / "predictions"
FIXTURES_DIR = ROOT / "fixtures"

for d in (DATA_RAW, DATA_PROCESSED, MODELS_DIR, PREDICTIONS_DIR, FIXTURES_DIR):
    d.mkdir(parents=True, exist_ok=True)

RESULTS_CSV_URL = (
    "https://raw.githubusercontent.com/martj42/international_results"
    "/master/results.csv"
)
RAW_RESULTS_PATH = DATA_RAW / "results.csv"
FEATURED_DATASET_PATH = DATA_PROCESSED / "matches_features.pkl"
TEAM_STATE_PATH = DATA_PROCESSED / "team_state.pkl"

MODEL_PATH = MODELS_DIR / "best_model.joblib"  # bundled sklearn Pipeline: preprocessing + model
MODEL_META_PATH = MODELS_DIR / "model_meta.json"
COMPARISON_RESULTS_PATH = MODELS_DIR / "model_comparison.json"

TODAY_FIXTURES_PATH = FIXTURES_DIR / "today_matches.csv"
TODAY_PREDICTIONS_PATH = PREDICTIONS_DIR / "today.json"

ROLLING_WINDOW = 10
ELO_K = 20
ELO_HOME_ADV = 60
ELO_INITIAL = 1500

RANDOM_STATE = 42
LABELS = ["away_win", "draw", "home_win"]  # sorted order used by sklearn LabelEncoder alternative
