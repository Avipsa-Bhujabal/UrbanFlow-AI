from __future__ import annotations

import json

import joblib
import numpy as np
import pandas as pd
import pytest

import src.models.train as model_training


def _training_data(rows: int = 96) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    pickup_hour = np.arange(rows) % 24
    day_of_week = np.arange(rows) % 7
    pickup_zone = np.where(np.arange(rows) % 3 == 0, "Midtown", "Chelsea")
    weather = np.where(np.arange(rows) % 5 == 0, "rain", "clear")
    rush_hour = np.isin(pickup_hour, [7, 8, 9, 16, 17, 18, 19]).astype(int)
    demand = 4 + (pickup_zone == "Midtown") * 5 + rush_hour * 7 + (weather == "rain") * 2
    demand = demand + rng.normal(0, 0.4, rows)

    return pd.DataFrame(
        {
            "pickup_zone": pickup_zone,
            "pickup_hour": pickup_hour,
            "day_of_week": day_of_week,
            "is_weekend": np.isin(day_of_week, [5, 6]).astype(int),
            "rush_hour_flag": rush_hour,
            "weather_condition": weather,
            "temperature_f": rng.normal(52, 8, rows),
            "precipitation_in": np.where(weather == "rain", 0.15, 0.0),
            "avg_trip_duration": 14 + rush_hour * 8 + rng.normal(0, 1, rows),
            "congestion_score": 7 + rush_hour * 5 + rng.normal(0, 0.8, rows),
            "demand": demand,
        }
    )


def test_training_generates_comparison_metrics_and_artifacts(tmp_path, monkeypatch):
    training_data = _training_data()
    monkeypatch.setattr(model_training, "load_training_data", lambda gold_dir: training_data)

    model_path = tmp_path / "demand_model.joblib"
    metrics_path = tmp_path / "model_metrics.json"
    importance_path = tmp_path / "model" / "feature_importance.csv"
    metrics = model_training.train_model(
        gold_dir=tmp_path / "gold",
        model_path=model_path,
        metrics_path=metrics_path,
        feature_importance_path=importance_path,
        tracking_uri=(tmp_path / "mlruns").as_uri(),
        experiment_name="urbanflow-test-comparison",
    )

    for model_name in ["baseline", "random_forest"]:
        assert {"mae", "rmse", "r2"} == set(metrics[model_name])
    assert {"mae_improvement", "rmse_improvement", "r2_improvement", "best_by_rmse"} == set(
        metrics["comparison"]
    )
    assert metrics["random_forest"]["rmse"] < metrics["baseline"]["rmse"]

    assert model_path.exists()
    assert metrics_path.exists()
    assert importance_path.exists()
    assert json.loads(metrics_path.read_text(encoding="utf-8"))["baseline"]["mae"] >= 0

    importance = pd.read_csv(importance_path)
    assert {"rank", "feature", "source_feature", "importance"} == set(importance.columns)
    assert importance["importance"].sum() == pytest.approx(1.0)
    assert importance["importance"].is_monotonic_decreasing

    saved_model = joblib.load(model_path)
    predictions = saved_model.predict(training_data[model_training.FEATURE_COLUMNS].head(2))
    assert len(predictions) == 2
