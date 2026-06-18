"""Export today's predictions to a static JSON file for the frontend/API.

Usage:
    python -m ml.export_predictions
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from ml.config import MODEL_META_PATH, TODAY_FIXTURES_PATH, TODAY_PREDICTIONS_PATH
from ml.predict import predict_fixtures


def export() -> None:
    predictions = predict_fixtures(TODAY_FIXTURES_PATH)
    meta = json.loads(MODEL_META_PATH.read_text()) if MODEL_META_PATH.exists() else {}

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_name": meta.get("model_name", "unknown"),
        "model_trained_at": meta.get("trained_at"),
        "count": len(predictions),
        "matches": predictions,
    }
    TODAY_PREDICTIONS_PATH.write_text(json.dumps(payload, indent=2))
    print(f"Exported {len(predictions)} predictions to {TODAY_PREDICTIONS_PATH}")


if __name__ == "__main__":
    export()
