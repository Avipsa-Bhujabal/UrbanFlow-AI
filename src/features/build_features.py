from __future__ import annotations

import numpy as np
import pandas as pd

from src.features.geospatial import add_h3_indexes, build_geospatial_gold_tables, export_folium_maps
from src.utils.io import export_csv, read_table, write_delta_style
from src.utils.paths import GOLD_DIR, MAPS_DIR, POWERBI_DIR, SILVER_DIR, ensure_directories


RUSH_HOURS = {7, 8, 9, 16, 17, 18, 19}
CORE_GOLD_TABLES = ["feature_table", "demand_by_zone", "demand_hourly", "congestion_top_zones", "kpis"]
GEOSPATIAL_GOLD_TABLES = [
    "gold_h3_demand",
    "gold_zone_heatmap",
    "gold_congestion_hotspots",
    "gold_od_flows",
]


def build_feature_table(
    taxi: pd.DataFrame,
    weather: pd.DataFrame,
    delays: pd.DataFrame,
    h3_resolution: int | str | None = None,
) -> pd.DataFrame:
    trips = taxi.copy()
    trips["pickup_hour"] = trips["pickup_datetime"].dt.hour
    trips["day_of_week"] = trips["pickup_datetime"].dt.dayofweek
    trips["is_weekend"] = trips["day_of_week"].isin([5, 6]).astype(int)
    trips["rush_hour_flag"] = trips["pickup_hour"].isin(RUSH_HOURS).astype(int)

    weather_cols = ["timestamp", "weather_condition", "temperature_f", "precipitation_in"]
    trips = trips.merge(weather[weather_cols], left_on="pickup_hour_ts", right_on="timestamp", how="left")
    trips["weather_condition"] = trips["weather_condition"].fillna("unknown")
    trips["temperature_f"] = trips["temperature_f"].fillna(trips["temperature_f"].median())
    trips["precipitation_in"] = trips["precipitation_in"].fillna(0)

    delay_hourly = (
        delays.groupby(["timestamp", "zone"], as_index=False)
        .agg(delay_minutes=("delay_minutes", "mean"), incident_count=("incident_count", "sum"))
    )
    trips = trips.merge(
        delay_hourly,
        left_on=["pickup_hour_ts", "pickup_zone"],
        right_on=["timestamp", "zone"],
        how="left",
        suffixes=("", "_delay"),
    )
    trips["delay_minutes"] = trips["delay_minutes"].fillna(0)
    trips["incident_count"] = trips["incident_count"].fillna(0)
    trips["congestion_score"] = (
        trips["trip_duration_min"] / trips["trip_distance"].clip(lower=0.2)
        + trips["delay_minutes"] * 0.35
        + trips["incident_count"] * 1.5
    ).round(2)
    return add_h3_indexes(trips, h3_resolution)


def build_gold_tables(features: pd.DataFrame) -> dict[str, pd.DataFrame]:
    demand_by_zone = (
        features.groupby("pickup_zone", as_index=False)
        .agg(
            demand_by_zone=("trip_id", "count"),
            avg_trip_duration=("trip_duration_min", "mean"),
            avg_fare=("fare_amount", "mean"),
            avg_distance=("trip_distance", "mean"),
            congestion_score=("congestion_score", "mean"),
        )
        .sort_values("demand_by_zone", ascending=False)
    )

    demand_hourly = (
        features.groupby(["pickup_hour_ts", "pickup_zone"], as_index=False)
        .agg(
            demand=("trip_id", "count"),
            avg_trip_duration=("trip_duration_min", "mean"),
            congestion_score=("congestion_score", "mean"),
            weather_condition=("weather_condition", lambda s: s.mode().iat[0] if not s.mode().empty else "unknown"),
            rush_hour_flag=("rush_hour_flag", "max"),
            is_weekend=("is_weekend", "max"),
            pickup_hour=("pickup_hour", "first"),
            day_of_week=("day_of_week", "first"),
            temperature_f=("temperature_f", "mean"),
            precipitation_in=("precipitation_in", "mean"),
        )
        .sort_values(["pickup_hour_ts", "pickup_zone"])
    )

    congestion_top_zones = demand_by_zone.sort_values("congestion_score", ascending=False).head(20)
    kpis = pd.DataFrame(
        [
            {
                "total_trips": int(features["trip_id"].count()),
                "unique_zones": int(features["pickup_zone"].nunique()),
                "avg_trip_duration": round(float(features["trip_duration_min"].mean()), 2),
                "avg_congestion_score": round(float(features["congestion_score"].mean()), 2),
                "total_fare": round(float(features["fare_amount"].sum()), 2),
            }
        ]
    )
    return {
        "feature_table": features,
        "demand_by_zone": demand_by_zone.round(2),
        "demand_hourly": demand_hourly.round(2),
        "congestion_top_zones": congestion_top_zones.round(2),
        "kpis": kpis,
    }


def _load_silver_features(
    silver_dir=SILVER_DIR,
    h3_resolution: int | str | None = None,
) -> pd.DataFrame:
    taxi = read_table(silver_dir / "taxi_trips")
    weather = read_table(silver_dir / "weather")
    delays = read_table(silver_dir / "transit_delays")
    taxi["pickup_datetime"] = pd.to_datetime(taxi["pickup_datetime"])
    taxi["dropoff_datetime"] = pd.to_datetime(taxi["dropoff_datetime"])
    taxi["pickup_hour_ts"] = pd.to_datetime(taxi["pickup_hour_ts"])
    weather["timestamp"] = pd.to_datetime(weather["timestamp"])
    delays["timestamp"] = pd.to_datetime(delays["timestamp"])
    return build_feature_table(taxi, weather, delays, h3_resolution=h3_resolution)


def _write_gold_tables(tables: dict[str, pd.DataFrame], gold_dir=GOLD_DIR) -> dict[str, pd.DataFrame]:
    for name, frame in tables.items():
        write_delta_style(frame, gold_dir / name)
    return tables


def build_core_gold(
    silver_dir=SILVER_DIR,
    gold_dir=GOLD_DIR,
    h3_resolution: int | str | None = None,
) -> dict[str, pd.DataFrame]:
    ensure_directories()
    features = _load_silver_features(silver_dir, h3_resolution=h3_resolution)
    return _write_gold_tables(build_gold_tables(features), gold_dir)


def build_geospatial_gold(
    gold_dir=GOLD_DIR,
    maps_dir=MAPS_DIR,
    h3_resolution: int | str | None = None,
) -> dict[str, pd.DataFrame]:
    ensure_directories()
    features = read_table(gold_dir / "feature_table")
    tables = build_geospatial_gold_tables(features, resolution=h3_resolution)
    _write_gold_tables(tables, gold_dir)
    export_folium_maps(tables, maps_dir)
    return tables


def export_powerbi_tables(
    gold_dir=GOLD_DIR,
    powerbi_dir=POWERBI_DIR,
    table_names: list[str] | None = None,
) -> dict[str, str]:
    ensure_directories()
    names = table_names or [*CORE_GOLD_TABLES, *GEOSPATIAL_GOLD_TABLES]
    exports = {}
    for name in names:
        target = export_csv(read_table(gold_dir / name), powerbi_dir / f"{name}.csv")
        exports[name] = str(target)
    return exports


def build_gold(
    silver_dir=SILVER_DIR,
    gold_dir=GOLD_DIR,
    powerbi_dir=POWERBI_DIR,
    maps_dir=MAPS_DIR,
    h3_resolution: int | str | None = None,
) -> dict[str, pd.DataFrame]:
    core_tables = build_core_gold(silver_dir, gold_dir, h3_resolution=h3_resolution)
    geospatial_tables = build_geospatial_gold(gold_dir, maps_dir, h3_resolution=h3_resolution)
    export_powerbi_tables(gold_dir, powerbi_dir)
    return {**core_tables, **geospatial_tables}


if __name__ == "__main__":
    for table, df in build_gold().items():
        print(f"{table}: {len(df):,} rows")
