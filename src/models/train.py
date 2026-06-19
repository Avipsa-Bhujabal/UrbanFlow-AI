from __future__ import annotations

import json
from pathlib import Path

import joblib
import mlflow
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from src.utils.io import read_table
from src.utils.paths import (
    FEATURE_IMPORTANCE_PATH,
    GOLD_DIR,
    METRICS_PATH,
    MODEL_PATH,
    ROOT,
    ensure_directories,
)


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

CATEGORICAL_FEATURES = ["pickup_zone", "weather_condition"]


def load_training_data(gold_dir: Path = GOLD_DIR) -> pd.DataFrame:
    df = read_table(gold_dir / "demand_hourly")
    return df.dropna(subset=["demand"]).copy()


def build_pipeline() -> Pipeline:
    numeric = [column for column in FEATURE_COLUMNS if column not in CATEGORICAL_FEATURES]
    preprocessor = ColumnTransformer(
        transformers=[
            ("categorical", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
            ("numeric", "passthrough", numeric),
        ]
    )
    model = RandomForestRegressor(n_estimators=160, random_state=42, min_samples_leaf=2)
    return Pipeline([("preprocess", preprocessor), ("model", model)])


def regression_metrics(actual: pd.Series, predicted: np.ndarray) -> dict[str, float]:
    return {
        "mae": round(float(mean_absolute_error(actual, predicted)), 4),
        "rmse": round(float(root_mean_squared_error(actual, predicted)), 4),
        "r2": round(float(r2_score(actual, predicted)), 4),
    }


def feature_importance_frame(pipeline: Pipeline) -> pd.DataFrame:
    transformed_names = pipeline.named_steps["preprocess"].get_feature_names_out()
    importances = pipeline.named_steps["model"].feature_importances_

    def source_feature(name: str) -> str:
        clean_name = name.split("__", 1)[-1]
        for feature in CATEGORICAL_FEATURES:
            if clean_name.startswith(f"{feature}_"):
                return feature
        return clean_name

    importance = pd.DataFrame(
        {
            "feature": transformed_names,
            "source_feature": [source_feature(name) for name in transformed_names],
            "importance": importances,
        }
    ).sort_values("importance", ascending=False, ignore_index=True)
    importance.insert(0, "rank", np.arange(1, len(importance) + 1))
    return importance


def train_model(
    *,
    gold_dir: Path = GOLD_DIR,
    model_path: Path = MODEL_PATH,
    metrics_path: Path = METRICS_PATH,
    feature_importance_path: Path = FEATURE_IMPORTANCE_PATH,
    tracking_uri: str | None = None,
    experiment_name: str = "urbanflow-demand-prediction",
) -> dict[str, object]:
    ensure_directories()
    model_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    feature_importance_path.parent.mkdir(parents=True, exist_ok=True)

    previous_tracking_uri = mlflow.get_tracking_uri()
    mlflow.set_tracking_uri(tracking_uri or (ROOT / "mlruns").as_uri())
    mlflow.set_experiment(experiment_name)

    data = load_training_data(gold_dir)
    x = data[FEATURE_COLUMNS]
    y = data["demand"]
    test_size = 0.25 if len(data) >= 20 else 0.1
    x_train, x_test, y_train, y_test = train_test_split(x, y, test_size=test_size, random_state=42)

    baseline = DummyRegressor(strategy="mean")
    baseline_x_train = np.zeros((len(y_train), 1))
    baseline_x_test = np.zeros((len(y_test), 1))
    pipeline = build_pipeline()

    try:
        with mlflow.start_run(run_name="demand-model-comparison"):
            with mlflow.start_run(run_name="mean-baseline", nested=True):
                baseline.fit(baseline_x_train, y_train)
                baseline_predictions = baseline.predict(baseline_x_test)
                baseline_metrics = regression_metrics(y_test, baseline_predictions)
                mlflow.log_param("model", "DummyRegressor")
                mlflow.log_param("strategy", "mean")
                mlflow.log_metrics(baseline_metrics)

            with mlflow.start_run(run_name="random-forest-demand", nested=True):
                pipeline.fit(x_train, y_train)
                random_forest_predictions = pipeline.predict(x_test)
                random_forest_metrics = regression_metrics(y_test, random_forest_predictions)
                mlflow.log_params(
                    {"model": "RandomForestRegressor", "n_estimators": 160, "min_samples_leaf": 2}
                )
                mlflow.log_metrics(random_forest_metrics)

                feature_importance = feature_importance_frame(pipeline)
                feature_importance.to_csv(feature_importance_path, index=False)
                mlflow.log_artifact(str(feature_importance_path), artifact_path="evaluation")
                mlflow.sklearn.log_model(pipeline, artifact_path="model")

            comparison = {
                "mae_improvement": round(baseline_metrics["mae"] - random_forest_metrics["mae"], 4),
                "rmse_improvement": round(baseline_metrics["rmse"] - random_forest_metrics["rmse"], 4),
                "r2_improvement": round(random_forest_metrics["r2"] - baseline_metrics["r2"], 4),
                "best_by_rmse": (
                    "random_forest"
                    if random_forest_metrics["rmse"] <= baseline_metrics["rmse"]
                    else "mean_baseline"
                ),
            }
            mlflow.log_metrics(
                {
                    "baseline_mae": baseline_metrics["mae"],
                    "baseline_rmse": baseline_metrics["rmse"],
                    "baseline_r2": baseline_metrics["r2"],
                    "random_forest_mae": random_forest_metrics["mae"],
                    "random_forest_rmse": random_forest_metrics["rmse"],
                    "random_forest_r2": random_forest_metrics["r2"],
                }
            )
    finally:
        mlflow.set_tracking_uri(previous_tracking_uri)

    metrics: dict[str, object] = {
        "baseline": baseline_metrics,
        "random_forest": random_forest_metrics,
        "comparison": comparison,
        "training_rows": int(len(x_train)),
        "test_rows": int(len(x_test)),
    }
    joblib.dump(pipeline, model_path)
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


def load_model(path: Path = MODEL_PATH) -> Pipeline:
    if not path.exists():
        train_model(model_path=path)
    return joblib.load(path)


if __name__ == "__main__":
    print(train_model())
