from __future__ import annotations

import json
from pathlib import Path

import joblib
import mlflow
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, root_mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from src.utils.io import read_table
from src.utils.paths import GOLD_DIR, METRICS_PATH, MODEL_PATH, OUTPUTS_DIR, ROOT, ensure_directories


FEATURE_COLUMNS = [
    "pickup_zone",
    "pickup_hour",
    "day_of_week",
    "is_weekend",
    "rush_hour_flag",
    "weather_condition",
    "temperature_f",
    "precipitation_in",
    "avg_trip_duration",
    "congestion_score",
]


def load_training_data(gold_dir: Path = GOLD_DIR) -> pd.DataFrame:
    df = read_table(gold_dir / "demand_hourly")
    return df.dropna(subset=["demand"]).copy()


def build_pipeline() -> Pipeline:
    categorical = ["pickup_zone", "weather_condition"]
    numeric = [col for col in FEATURE_COLUMNS if col not in categorical]
    preprocessor = ColumnTransformer(
        transformers=[
            ("categorical", OneHotEncoder(handle_unknown="ignore"), categorical),
            ("numeric", "passthrough", numeric),
        ]
    )
    model = RandomForestRegressor(n_estimators=160, random_state=42, min_samples_leaf=2)
    return Pipeline([("preprocess", preprocessor), ("model", model)])


def train_model() -> dict[str, float]:
    ensure_directories()
    mlflow.set_tracking_uri((ROOT / "mlruns").as_uri())
    mlflow.set_experiment("urbanflow-demand-prediction")

    data = load_training_data()
    x = data[FEATURE_COLUMNS]
    y = data["demand"]
    test_size = 0.25 if len(data) >= 20 else 0.1
    x_train, x_test, y_train, y_test = train_test_split(x, y, test_size=test_size, random_state=42)

    pipeline = build_pipeline()
    with mlflow.start_run(run_name="random-forest-demand"):
        pipeline.fit(x_train, y_train)
        preds = pipeline.predict(x_test)
        metrics = {
            "mae": round(float(mean_absolute_error(y_test, preds)), 4),
            "rmse": round(float(root_mean_squared_error(y_test, preds)), 4),
            "r2": round(float(r2_score(y_test, preds)), 4),
            "training_rows": int(len(x_train)),
            "test_rows": int(len(x_test)),
        }
        mlflow.log_params({"model": "RandomForestRegressor", "n_estimators": 160, "min_samples_leaf": 2})
        mlflow.log_metrics({k: v for k, v in metrics.items() if isinstance(v, float)})
        mlflow.sklearn.log_model(pipeline, artifact_path="model")

    joblib.dump(pipeline, MODEL_PATH)
    METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


def load_model(path: Path = MODEL_PATH) -> Pipeline:
    if not path.exists():
        train_model()
    return joblib.load(path)


if __name__ == "__main__":
    print(train_model())
