from __future__ import annotations

import pandas as pd

from src.features.build_features import build_feature_table, build_gold_tables


def test_feature_table_creates_required_columns():
    taxi = pd.DataFrame(
        {
            "trip_id": [1],
            "pickup_datetime": [pd.Timestamp("2025-01-06 08:10:00")],
            "dropoff_datetime": [pd.Timestamp("2025-01-06 08:35:00")],
            "pickup_hour_ts": [pd.Timestamp("2025-01-06 08:00:00")],
            "pickup_zone": ["Midtown"],
            "dropoff_zone": ["Chelsea"],
            "trip_distance": [3.2],
            "fare_amount": [22.5],
            "trip_duration_min": [25.0],
        }
    )
    weather = pd.DataFrame(
        {
            "timestamp": [pd.Timestamp("2025-01-06 08:00:00")],
            "weather_condition": ["rain"],
            "temperature_f": [42],
            "precipitation_in": [0.2],
        }
    )
    delays = pd.DataFrame(
        {
            "timestamp": [pd.Timestamp("2025-01-06 08:00:00")],
            "zone": ["Midtown"],
            "delay_minutes": [12],
            "incident_count": [1],
        }
    )

    features = build_feature_table(taxi, weather, delays)

    for column in [
        "pickup_hour",
        "day_of_week",
        "is_weekend",
        "rush_hour_flag",
        "weather_condition",
        "congestion_score",
    ]:
        assert column in features.columns
    assert features.loc[0, "rush_hour_flag"] == 1
    assert features.loc[0, "weather_condition"] == "rain"


def test_gold_tables_include_demand_and_kpis():
    features = pd.DataFrame(
        {
            "trip_id": [1, 2],
            "pickup_datetime": pd.to_datetime(["2025-01-06 08:00:00", "2025-01-06 08:20:00"]),
            "pickup_hour_ts": pd.to_datetime(["2025-01-06 08:00:00", "2025-01-06 08:00:00"]),
            "pickup_zone": ["Midtown", "Midtown"],
            "trip_duration_min": [20, 30],
            "fare_amount": [18, 25],
            "trip_distance": [2.5, 3.0],
            "congestion_score": [12, 16],
            "weather_condition": ["clear", "clear"],
            "rush_hour_flag": [1, 1],
            "is_weekend": [0, 0],
            "pickup_hour": [8, 8],
            "day_of_week": [0, 0],
            "temperature_f": [45, 45],
            "precipitation_in": [0, 0],
        }
    )

    tables = build_gold_tables(features)

    assert tables["demand_by_zone"].loc[0, "demand_by_zone"] == 2
    assert tables["demand_hourly"].loc[0, "demand"] == 2
    assert tables["kpis"].loc[0, "total_trips"] == 2
