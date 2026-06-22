from __future__ import annotations

import os
from pathlib import Path


def project_root() -> Path:
    return Path(os.getenv("URBANFLOW_BASE_DIR", Path(__file__).resolve().parents[2])).resolve()


ROOT = project_root()
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
RAW_TAXI_DIR = RAW_DIR / "taxi"
RAW_WEATHER_DIR = RAW_DIR / "weather"
RAW_TRANSIT_DIR = RAW_DIR / "transit"
BRONZE_DIR = DATA_DIR / "bronze"
SILVER_DIR = DATA_DIR / "silver"
GOLD_DIR = DATA_DIR / "gold"
OUTPUTS_DIR = ROOT / "outputs"
POWERBI_DIR = OUTPUTS_DIR / "powerbi"
MAPS_DIR = OUTPUTS_DIR / "maps"
MODEL_DIR = OUTPUTS_DIR / "model"
STREAMING_DIR = OUTPUTS_DIR / "streaming"
MODEL_PATH = OUTPUTS_DIR / "demand_model.joblib"
METRICS_PATH = OUTPUTS_DIR / "model_metrics.json"
FEATURE_IMPORTANCE_PATH = MODEL_DIR / "feature_importance.csv"
LIVE_DEMAND_PATH = STREAMING_DIR / "live_demand_by_zone.csv"
LIVE_CONGESTION_PATH = STREAMING_DIR / "live_congestion_by_zone.csv"
LIVE_H3_DEMAND_PATH = STREAMING_DIR / "live_h3_demand.csv"
LATEST_EVENTS_PATH = STREAMING_DIR / "latest_events.json"


def ensure_directories() -> None:
    for path in [
        RAW_DIR,
        RAW_TAXI_DIR,
        RAW_WEATHER_DIR,
        RAW_TRANSIT_DIR,
        BRONZE_DIR,
        SILVER_DIR,
        GOLD_DIR,
        OUTPUTS_DIR,
        POWERBI_DIR,
        MAPS_DIR,
        MODEL_DIR,
        STREAMING_DIR,
    ]:
        path.mkdir(parents=True, exist_ok=True)
