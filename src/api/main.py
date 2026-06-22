from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import pandas as pd
from fastapi import FastAPI
from pydantic import BaseModel, Field

from src.copilot import CopilotService
from src.models.train import FEATURE_COLUMNS, load_model
from src.utils.io import read_table
from src.utils.paths import (
    GOLD_DIR,
    LATEST_EVENTS_PATH,
    LIVE_CONGESTION_PATH,
    LIVE_DEMAND_PATH,
    MODEL_PATH,
)


app = FastAPI(title="UrbanFlow AI API", version="0.1.0")


class DemandPredictionRequest(BaseModel):
    pickup_zone: str = Field(examples=["Midtown"])
    pickup_hour: int = Field(ge=0, le=23, examples=[8])
    day_of_week: int = Field(ge=0, le=6, examples=[1])
    is_weekend: int = Field(ge=0, le=1, examples=[0])
    rush_hour_flag: int = Field(ge=0, le=1, examples=[1])
    weather_condition: str = Field(examples=["rain"])
    temperature_f: float = Field(examples=[48.0])
    precipitation_in: float = Field(ge=0, examples=[0.1])
    avg_trip_duration: float = Field(gt=0, examples=[22.5])
    congestion_score: float = Field(ge=0, examples=[14.2])


class CopilotQuestionRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500, examples=["Which zones have the highest demand?"])
    max_results: int = Field(default=5, ge=1, le=10)


@lru_cache(maxsize=1)
def _demand_by_zone() -> pd.DataFrame:
    return read_table(GOLD_DIR / "demand_by_zone")


@lru_cache(maxsize=1)
def _congestion() -> pd.DataFrame:
    return read_table(GOLD_DIR / "congestion_top_zones")


@lru_cache(maxsize=1)
def _h3_demand() -> pd.DataFrame:
    return read_table(GOLD_DIR / "gold_h3_demand")


@lru_cache(maxsize=1)
def _geo_hotspots() -> pd.DataFrame:
    return read_table(GOLD_DIR / "gold_congestion_hotspots")


@lru_cache(maxsize=1)
def _od_flows() -> pd.DataFrame:
    return read_table(GOLD_DIR / "gold_od_flows")


@lru_cache(maxsize=1)
def _model():
    return load_model(MODEL_PATH)


@lru_cache(maxsize=1)
def _copilot() -> CopilotService:
    return CopilotService()


def _read_live_csv(path: Path, limit: int) -> list[dict]:
    if not path.exists() or path.stat().st_size == 0:
        return []
    try:
        return pd.read_csv(path).head(limit).to_dict(orient="records")
    except (pd.errors.EmptyDataError, OSError):
        return []


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "urbanflow-ai"}


@app.get("/zones/demand")
def zones_demand(limit: int = 25) -> list[dict]:
    df = _demand_by_zone().head(limit)
    return df.to_dict(orient="records")


@app.post("/predict/demand")
def predict_demand(payload: DemandPredictionRequest) -> dict[str, float | str]:
    row = pd.DataFrame([payload.model_dump()])[FEATURE_COLUMNS]
    prediction = max(0.0, float(_model().predict(row)[0]))
    return {"pickup_zone": payload.pickup_zone, "predicted_hourly_demand": round(prediction, 2)}


@app.get("/congestion/top-zones")
def congestion_top_zones(limit: int = 10) -> list[dict]:
    return _congestion().head(limit).to_dict(orient="records")


@app.get("/geo/h3-demand")
def geo_h3_demand(limit: int = 100) -> list[dict]:
    return _h3_demand().head(limit).to_dict(orient="records")


@app.get("/geo/congestion-hotspots")
def geo_congestion_hotspots(limit: int = 100) -> list[dict]:
    return _geo_hotspots().head(limit).to_dict(orient="records")


@app.get("/geo/od-flows")
def geo_od_flows(limit: int = 100) -> list[dict]:
    return _od_flows().head(limit).to_dict(orient="records")


@app.get("/live/demand")
def live_demand(limit: int = 100) -> list[dict]:
    return _read_live_csv(LIVE_DEMAND_PATH, limit)


@app.get("/live/congestion")
def live_congestion(limit: int = 100) -> list[dict]:
    return _read_live_csv(LIVE_CONGESTION_PATH, limit)


@app.get("/live/events/latest")
def live_events_latest(limit: int = 25) -> dict:
    if not LATEST_EVENTS_PATH.exists() or LATEST_EVENTS_PATH.stat().st_size == 0:
        return {"generated_at": None, "event_count": 0, "events": []}
    try:
        payload = json.loads(LATEST_EVENTS_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"generated_at": None, "event_count": 0, "events": []}
    payload["events"] = payload.get("events", [])[:limit]
    return payload


@app.post("/copilot/ask")
def ask_copilot(payload: CopilotQuestionRequest) -> dict[str, object]:
    return _copilot().ask(payload.question, payload.max_results).to_dict()
