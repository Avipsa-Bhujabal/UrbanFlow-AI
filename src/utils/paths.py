from __future__ import annotations

import os
from pathlib import Path


def project_root() -> Path:
    return Path(os.getenv("URBANFLOW_BASE_DIR", Path(__file__).resolve().parents[2])).resolve()


ROOT = project_root()
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
BRONZE_DIR = DATA_DIR / "bronze"
SILVER_DIR = DATA_DIR / "silver"
GOLD_DIR = DATA_DIR / "gold"
OUTPUTS_DIR = ROOT / "outputs"
POWERBI_DIR = OUTPUTS_DIR / "powerbi"
MODEL_PATH = OUTPUTS_DIR / "demand_model.joblib"
METRICS_PATH = OUTPUTS_DIR / "model_metrics.json"


def ensure_directories() -> None:
    for path in [RAW_DIR, BRONZE_DIR, SILVER_DIR, GOLD_DIR, OUTPUTS_DIR, POWERBI_DIR]:
        path.mkdir(parents=True, exist_ok=True)
