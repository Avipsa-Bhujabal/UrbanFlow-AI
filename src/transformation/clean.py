from __future__ import annotations

import pandas as pd

from src.utils.geo import ensure_trip_coordinates
from src.utils.io import read_table, write_delta_style
from src.utils.paths import BRONZE_DIR, SILVER_DIR, ensure_directories


def clean_taxi_trips(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["pickup_datetime"] = pd.to_datetime(df["pickup_datetime"], errors="coerce")
    df["dropoff_datetime"] = pd.to_datetime(df["dropoff_datetime"], errors="coerce")
    df["pickup_zone"] = df["pickup_zone"].fillna("Unknown").astype(str).str.strip().str.title()
    df["dropoff_zone"] = df["dropoff_zone"].fillna("Unknown").astype(str).str.strip().str.title()
    df["trip_distance"] = pd.to_numeric(df["trip_distance"], errors="coerce")
    df["fare_amount"] = pd.to_numeric(df["fare_amount"], errors="coerce")
    df["passenger_count"] = pd.to_numeric(df.get("passenger_count", 1), errors="coerce").fillna(1).clip(1, 6)
    df["trip_duration_min"] = (df["dropoff_datetime"] - df["pickup_datetime"]).dt.total_seconds() / 60
    df = df.dropna(subset=["pickup_datetime", "dropoff_datetime", "trip_distance", "fare_amount"])
    df = df[
        (df["trip_duration_min"].between(1, 240))
        & (df["trip_distance"].between(0.1, 60))
        & (df["fare_amount"].between(1, 500))
    ]
    df["pickup_hour_ts"] = df["pickup_datetime"].dt.floor("h")
    return ensure_trip_coordinates(df).reset_index(drop=True)


def clean_weather(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce").dt.floor("h")
    df["temperature_f"] = pd.to_numeric(df.get("temperature_f"), errors="coerce")
    df["precipitation_in"] = pd.to_numeric(df.get("precipitation_in"), errors="coerce").fillna(0)
    df["temp"] = pd.to_numeric(df.get("temp", df["temperature_f"]), errors="coerce")
    df["precipitation"] = pd.to_numeric(
        df.get("precipitation", df["precipitation_in"]), errors="coerce"
    ).fillna(0)
    df["wind"] = pd.to_numeric(df.get("wind", pd.Series(0, index=df.index)), errors="coerce").fillna(0)
    df["location"] = df.get("location", pd.Series("New York City", index=df.index)).fillna("New York City")
    df["date"] = df["timestamp"].dt.date
    df["hour"] = df["timestamp"].dt.hour
    df["weather_condition"] = df.get("weather_condition", "unknown").fillna("unknown").astype(str).str.lower()
    df = df.dropna(subset=["timestamp", "temperature_f"])
    return df.drop_duplicates("timestamp").reset_index(drop=True)


def clean_transit_delays(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce").dt.floor("h")
    df["zone"] = df["zone"].fillna("Unknown").astype(str).str.strip().str.title()
    df["route"] = df.get("route", pd.Series("Unknown", index=df.index)).fillna("Unknown").astype(str).str.strip()
    df["delay_minutes"] = pd.to_numeric(df.get("delay_minutes"), errors="coerce").fillna(0).clip(lower=0)
    df["incident_count"] = pd.to_numeric(df.get("incident_count"), errors="coerce").fillna(0).clip(lower=0)
    df = df.dropna(subset=["timestamp"])
    return df.reset_index(drop=True)


def build_silver(bronze_dir=BRONZE_DIR, silver_dir=SILVER_DIR) -> dict[str, pd.DataFrame]:
    ensure_directories()
    taxi = clean_taxi_trips(read_table(bronze_dir / "taxi_trips"))
    weather = clean_weather(read_table(bronze_dir / "weather"))
    delays = clean_transit_delays(read_table(bronze_dir / "transit_delays"))

    write_delta_style(taxi, silver_dir / "taxi_trips")
    write_delta_style(weather, silver_dir / "weather")
    write_delta_style(delays, silver_dir / "transit_delays")
    return {"taxi_trips": taxi, "weather": weather, "transit_delays": delays}


if __name__ == "__main__":
    for table, df in build_silver().items():
        print(f"{table}: {len(df):,} rows")
