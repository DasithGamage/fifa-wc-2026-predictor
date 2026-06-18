# FIFA World Cup 2026 Match Predictor

Predicts day-by-day FIFA World Cup 2026 match outcomes (home win / draw /
away win) with probabilities and a confidence level, using a model trained
on the full history of international football results.

```
data/            raw + processed datasets
ml/              feature engineering, training, comparison, prediction
models/          trained model + comparison results (generated)
predictions/     today.json export consumed by the API/frontend (generated)
fixtures/        CSV of upcoming matches to predict (edit this daily)
backend/app/     FastAPI server exposing the predictions as JSON
frontend/        React + Vite + Tailwind dashboard
```

## How it works

1. **Data**: [martj42/international_results](https://github.com/martj42/international_results)
   — every international match since 1872, updated regularly.
2. **Features** (`ml/data_pipeline.py`, `ml/elo.py`) — all computed from
   information available *before* kickoff, so there's no leakage:
   - Elo ratings (home-advantage + goal-margin adjusted)
   - Rolling form (points per game, goals for/against) over the last 10 matches
   - Head-to-head win rate between the two teams
   - Rest days since each team's last match
   - Tournament type (World Cup / qualifier / continental / friendly / other)
   - Neutral venue flag
3. **Model**: a single multiclass classifier (`home_win` / `draw` /
   `away_win`) rather than three separate binary models — see the docstring
   in `ml/features.py` for why. Candidates compared: Logistic Regression,
   Random Forest, and a gradient-boosting model. On a standard x86_64
   machine, `pip install xgboost lightgbm catboost` and they'll be picked up
   automatically by `ml/model_zoo.py` as extra candidates.

   > **Note**: this environment is Windows ARM64 without MSVC/CMake build
   > tools, so XGBoost/LightGBM/CatBoost/pyarrow can't be compiled here.
   > The pipeline falls back to scikit-learn's `HistGradientBoostingClassifier`
   > and pickle (instead of parquet) so everything still runs end-to-end.
4. **Validation**: time-based split (train on older matches, test on the most
   recent ~15%) — never random-shuffled, since that would leak future Elo/
   form information into training.
5. **Frontend**: only ever reads `GET /api/predictions/today` — it has no
   idea which model produced the numbers.

## Setup

```bash
pip install -r requirements.txt
cd frontend && npm install
```

## Daily workflow

```bash
python -m ml.update_data          # refresh data/raw/results.csv from GitHub
python -m ml.data_pipeline         # rebuild features + team state (Elo/form/h2h)
python -m ml.compare_models        # compare candidate models, pick the best by log loss
python -m ml.train                 # refit the best model on full history, save it
python -m ml.export_predictions    # write predictions/today.json
```

Edit `fixtures/today_matches.csv` to list the day's matches (columns:
`date,home_team,away_team,tournament,neutral,kickoff_time`). Team names must
match the spelling used in `data/raw/results.csv`.

## Backend

```bash
uvicorn backend.app.main:app --reload --port 8000
```

Endpoints:
- `GET /api/predictions/today` — today's predictions (flags, probabilities, confidence)
- `POST /api/predictions/refresh` — re-runs `ml.export_predictions` and returns the result
- `GET /api/models/comparison` — last model comparison results
- `GET /api/models/meta` — metadata about the currently trained model

## Frontend

```bash
cd frontend
npm run dev      # http://localhost:5173
```

Set `VITE_API_BASE_URL` in `frontend/.env.development` if the backend isn't
on `http://127.0.0.1:8000`.

## Quick test

A sample `fixtures/today_matches.csv` (France v Senegal, Iraq v Norway,
Argentina v Algeria, Austria v Jordan, Portugal v DR Congo) and a
pre-trained `models/best_model.joblib` are included, so after `pip install
-r requirements.txt` you can run the backend + frontend immediately and see
real predictions without retraining anything.
