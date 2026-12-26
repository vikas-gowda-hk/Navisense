"""Loads the saved model. If it is missing or was made by another scikit-learn
version, the simple queue formula answers instead and the result says so."""
import json
import logging
from functools import lru_cache

import joblib
import numpy as np
import sklearn

from ml.queue_model import MODEL_DIR, baseline_minutes, feature_row

log = logging.getLogger("navisense.ml")


@lru_cache
def model_info() -> dict:
    path = MODEL_DIR / "metrics.json"
    return json.loads(path.read_text()) if path.exists() else {}


@lru_cache
def _models():
    path = MODEL_DIR / "recovery.joblib"
    if not path.exists() or model_info().get("sklearn") != sklearn.__version__:
        log.warning("Recovery model missing or outdated. Run: python -m ml.train")
        return None
    return joblib.load(path)


def predict_recovery(row: dict) -> dict:
    """Returns a range in minutes, never one exact time."""
    saved = _models()
    if saved is None:
        middle = baseline_minutes(row)
        low, high, method = middle * 0.7, middle * 1.5, "queue_formula"
    else:
        x = np.array([feature_row(row)])
        low, middle, high = sorted(float(saved["models"][q].predict(x)[0]) for q in (0.2, 0.5, 0.8))
        low, high = low - saved["margin"], high + saved["margin"]
        method = "ml_synthetic"
    low5 = max(5, int(low // 5 * 5))
    high5 = max(low5 + 5, int(-(-high // 5) * 5))
    return {"low_min": low5, "likely_min": round(middle), "high_min": high5, "method": method,
            "formula_min": round(baseline_minutes(row))}
