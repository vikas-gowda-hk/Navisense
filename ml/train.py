"""Trains the congestion-recovery model.  Run:  python -m ml.train

It compares a simple queue formula, a Random Forest and gradient boosting (and
XGBoost, if you install it). The app needs a range, not one number, so the saved
model is three quantile models: 20%, 50% and 80%.
"""
import json
from datetime import UTC, datetime

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import train_test_split

from ml.generate_data import generate
from ml.queue_model import MODEL_DIR, baseline_minutes, feature_row


def to_matrix(rows: pd.DataFrame) -> np.ndarray:
    return np.array([feature_row(row) for row in rows.to_dict("records")])


def train(rows: int = 12_000) -> dict:
    data = generate(rows)
    fit, test = train_test_split(data, test_size=0.2, random_state=7)
    fit, calibration = train_test_split(fit, test_size=0.2, random_state=7)
    x, y, x_test, y_test = to_matrix(fit), fit["recovery_min"], to_matrix(test), test["recovery_min"]

    scores = {"queue_formula": mean_absolute_error(y_test, [baseline_minutes(r) for r in test.to_dict("records")])}
    forest = RandomForestRegressor(n_estimators=200, min_samples_leaf=8, criterion="squared_error", n_jobs=-1,
                                   random_state=7).fit(x, y)
    scores["random_forest"] = mean_absolute_error(y_test, forest.predict(x_test))
    try:
        from xgboost import XGBRegressor
        xgb = XGBRegressor(n_estimators=400, max_depth=6, learning_rate=0.05, objective="reg:absoluteerror").fit(x, y)
        scores["xgboost"] = mean_absolute_error(y_test, xgb.predict(x_test))
    except ImportError:
        pass  # optional: pip install xgboost

    models = {q: HistGradientBoostingRegressor(loss="quantile", quantile=q, max_iter=140, learning_rate=0.05,
                                               max_depth=5, min_samples_leaf=60, random_state=7).fit(x, y) for q in (0.2, 0.5, 0.8)}
    # Quantile models are usually over-confident on new data, so the range is widened by a
    # margin measured on rows the models have not seen ("conformal" calibration).
    x_cal, y_cal = to_matrix(calibration), calibration["recovery_min"]
    misses = np.maximum(models[0.2].predict(x_cal) - y_cal, y_cal - models[0.8].predict(x_cal))
    margin = max(0.0, float(np.quantile(misses, 0.6)))

    predicted = {q: m.predict(x_test) for q, m in models.items()}
    scores["gradient_boosting_median"] = mean_absolute_error(y_test, predicted[0.5])
    inside = ((y_test >= predicted[0.2] - margin) & (y_test <= predicted[0.8] + margin)).mean()

    metrics = {
        "data": "synthetic", "rows": len(data), "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "sklearn": sklearn.__version__, "saved_model": "gradient boosting, 20/50/80% quantiles",
        "mean_absolute_error_min": {k: round(float(v), 1) for k, v in scores.items()},
        "range_target": 0.6, "range_margin_min": round(margin, 1), "range_coverage": round(float(inside), 3),
        "warning": "Scores describe synthetic test data only. They say nothing about accuracy on real roads.",
    }
    MODEL_DIR.mkdir(exist_ok=True)
    joblib.dump({"models": models, "margin": margin}, MODEL_DIR / "recovery.joblib", compress=3)
    (MODEL_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2))
    return metrics


if __name__ == "__main__":
    print(json.dumps(train(), indent=2))
