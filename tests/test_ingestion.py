from __future__ import annotations

import pandas as pd
import pytest

from src.config import get_data_mode
from src.ingestion.normalize import normalize_taxi_data, normalize_transit_data, normalize_weather_data


def test_normalize_nyc_tlc_taxi_schema():
    raw = pd.DataFrame(
        {
            "tpep_pickup_datetime": ["2025-01-15 08:10:00"],
            "tpep_dropoff_datetime": ["2025-01-15 08:35:00"],
            "PULocationID": [161],
            "DOLocationID": [230],
            "passenger_count": [2],
            "trip_distance": [3.4],
            "fare_amount": [22.5],
        }
    )

    normalized = normalize_taxi_data(raw)

    assert {
        "trip_id",
        "pickup_datetime",
        "dropoff_datetime",
        "pickup_zone",
        "dropoff_zone",
        "pickup_latitude",
        "pickup_longitude",
        "dropoff_latitude",
        "dropoff_longitude",
        "passenger_count",
        "trip_distance",
        "fare_amount",
    }.issubset(normalized.columns)
    assert normalized.loc[0, "pickup_zone"] == "TLC Zone 161"
    assert normalized.loc[0, "dropoff_zone"] == "TLC Zone 230"
    assert normalized.loc[0, "trip_id"] == 1
    assert 40.45 <= normalized.loc[0, "pickup_latitude"] <= 41.0
    assert -74.3 <= normalized.loc[0, "pickup_longitude"] <= -73.65


def test_normalize_noaa_weather_schema():
    raw = pd.DataFrame(
        {
            "DATE": ["2025-01-15 08:00:00"],
            "NAME": ["CENTRAL PARK, NY US"],
            "TAVG": [42.0],
            "PRCP": [0.12],
            "AWND": [8.5],
        }
    )

    normalized = normalize_weather_data(raw)

    required = {"date", "hour", "location", "weather_condition", "temp", "precipitation", "wind"}
    assert required.issubset(normalized.columns)
    assert normalized.loc[0, "hour"] == 8
    assert normalized.loc[0, "location"] == "CENTRAL PARK, NY US"
    assert normalized.loc[0, "weather_condition"] == "rain"
    assert normalized.loc[0, "temperature_f"] == 42.0


def test_normalize_transit_delay_schema():
    raw = pd.DataFrame(
        {
            "route_id": ["A"],
            "station": ["Midtown"],
            "delay": [12.5],
            "event_time": ["2025-01-15 08:20:00"],
        }
    )

    normalized = normalize_transit_data(raw)

    assert {"route", "zone", "delay_minutes", "timestamp"}.issubset(normalized.columns)
    assert normalized.loc[0, "route"] == "A"
    assert normalized.loc[0, "zone"] == "Midtown"
    assert normalized.loc[0, "delay_minutes"] == 12.5


def test_data_mode_validation(monkeypatch):
    monkeypatch.setenv("URBANFLOW_DATA_MODE", "real")
    assert get_data_mode() == "real"
    assert get_data_mode("synthetic") == "synthetic"
    with pytest.raises(ValueError, match="Invalid data_mode"):
        get_data_mode("unsupported")
