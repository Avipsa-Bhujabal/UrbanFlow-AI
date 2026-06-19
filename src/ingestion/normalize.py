from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import pandas as pd

from src.utils.geo import ensure_trip_coordinates


def _column_lookup(df: pd.DataFrame) -> dict[str, str]:
    return {str(column).strip().lower(): column for column in df.columns}


def _find_column(df: pd.DataFrame, aliases: Iterable[str]) -> str | None:
    lookup = _column_lookup(df)
    for alias in aliases:
        if alias.lower() in lookup:
            return lookup[alias.lower()]
    return None


def _series(
    df: pd.DataFrame,
    aliases: Iterable[str],
    *,
    default: object = np.nan,
    required: bool = False,
    field_name: str,
) -> pd.Series:
    column = _find_column(df, aliases)
    if column is not None:
        return df[column]
    if required:
        accepted = ", ".join(aliases)
        raise ValueError(f"Missing required {field_name} column. Accepted names: {accepted}")
    return pd.Series(default, index=df.index)


def _zone_values(values: pd.Series) -> pd.Series:
    numeric = pd.to_numeric(values, errors="coerce")
    result = values.fillna("Unknown").astype(str).str.strip()
    numeric_mask = numeric.notna()
    result.loc[numeric_mask] = "TLC Zone " + numeric.loc[numeric_mask].astype(int).astype(str)
    return result.replace({"": "Unknown", "nan": "Unknown", "None": "Unknown"})


def normalize_taxi_data(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize common NYC TLC yellow/green taxi columns to the trip schema."""
    pickup = _series(
        df,
        ["pickup_datetime", "tpep_pickup_datetime", "lpep_pickup_datetime", "pickup_time"],
        required=True,
        field_name="pickup timestamp",
    )
    dropoff = _series(
        df,
        ["dropoff_datetime", "tpep_dropoff_datetime", "lpep_dropoff_datetime", "dropoff_time"],
        required=True,
        field_name="dropoff timestamp",
    )
    pickup_zone = _series(
        df,
        ["pickup_zone", "pulocationid", "pu_location_id", "pickup_location_id"],
        required=True,
        field_name="pickup zone",
    )
    dropoff_zone = _series(
        df,
        ["dropoff_zone", "dolocationid", "do_location_id", "dropoff_location_id"],
        required=True,
        field_name="dropoff zone",
    )

    trip_ids = _series(df, ["trip_id", "id"], field_name="trip id")
    generated_ids = pd.Series(np.arange(1, len(df) + 1), index=df.index)
    trip_ids = trip_ids.where(trip_ids.notna(), generated_ids)

    normalized = pd.DataFrame(
        {
            "trip_id": trip_ids,
            "pickup_datetime": pd.to_datetime(pickup, errors="coerce"),
            "dropoff_datetime": pd.to_datetime(dropoff, errors="coerce"),
            "pickup_zone": _zone_values(pickup_zone),
            "dropoff_zone": _zone_values(dropoff_zone),
            "pickup_latitude": pd.to_numeric(
                _series(
                    df,
                    ["pickup_latitude", "pickup_lat", "pu_latitude", "start_latitude"],
                    field_name="pickup latitude",
                ),
                errors="coerce",
            ),
            "pickup_longitude": pd.to_numeric(
                _series(
                    df,
                    ["pickup_longitude", "pickup_lon", "pickup_lng", "pu_longitude", "start_longitude"],
                    field_name="pickup longitude",
                ),
                errors="coerce",
            ),
            "dropoff_latitude": pd.to_numeric(
                _series(
                    df,
                    ["dropoff_latitude", "dropoff_lat", "do_latitude", "end_latitude"],
                    field_name="dropoff latitude",
                ),
                errors="coerce",
            ),
            "dropoff_longitude": pd.to_numeric(
                _series(
                    df,
                    ["dropoff_longitude", "dropoff_lon", "dropoff_lng", "do_longitude", "end_longitude"],
                    field_name="dropoff longitude",
                ),
                errors="coerce",
            ),
            "passenger_count": pd.to_numeric(
                _series(df, ["passenger_count", "passengers"], default=1, field_name="passenger count"),
                errors="coerce",
            ).fillna(1),
            "trip_distance": pd.to_numeric(
                _series(df, ["trip_distance", "distance", "trip_miles"], required=True, field_name="trip distance"),
                errors="coerce",
            ),
            "fare_amount": pd.to_numeric(
                _series(df, ["fare_amount", "fare", "total_amount"], required=True, field_name="fare amount"),
                errors="coerce",
            ),
        }
    )
    return ensure_trip_coordinates(normalized)


def _noaa_numeric(values: pd.Series, *, encoded_tenths: bool = False) -> pd.Series:
    text = values.astype(str).str.extract(r"^\s*([+-]?\d+(?:\.\d+)?)", expand=False)
    numeric = pd.to_numeric(text, errors="coerce")
    if encoded_tenths:
        numeric = numeric / 10
    return numeric


def normalize_weather_data(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize NOAA-style observations while retaining pipeline compatibility aliases."""
    date_column = _find_column(df, ["timestamp", "date", "datetime", "observation_time", "time"])
    if date_column is None:
        raise ValueError("Missing required weather date/timestamp column.")

    timestamps = pd.to_datetime(df[date_column], errors="coerce")
    hour_values = _series(df, ["hour", "observation_hour"], field_name="hour")
    parsed_hours = pd.to_numeric(hour_values, errors="coerce")
    if parsed_hours.notna().any():
        timestamps = timestamps.dt.normalize() + pd.to_timedelta(parsed_hours.fillna(0), unit="h")

    temp_column = _find_column(df, ["temp", "temperature_f", "temperature", "tavg", "tmp"])
    if temp_column is None:
        raise ValueError("Missing required weather temperature column.")
    temp = _noaa_numeric(df[temp_column], encoded_tenths=temp_column.lower() == "tmp")
    if temp_column.lower() == "tmp":
        temp = temp * 9 / 5 + 32

    precipitation_column = _find_column(df, ["precipitation", "precipitation_in", "prcp", "precip"])
    precipitation = (
        _noaa_numeric(df[precipitation_column])
        if precipitation_column
        else pd.Series(0.0, index=df.index)
    )
    wind_column = _find_column(df, ["wind", "wind_speed", "awnd"])
    wind = _noaa_numeric(df[wind_column]) if wind_column else pd.Series(0.0, index=df.index)

    condition_column = _find_column(df, ["weather_condition", "condition", "conditions", "weather"])
    if condition_column:
        condition = df[condition_column].fillna("unknown").astype(str).str.strip().str.lower()
    else:
        snow_column = _find_column(df, ["snow", "snowfall"])
        snow = _noaa_numeric(df[snow_column]).fillna(0) if snow_column else pd.Series(0.0, index=df.index)
        condition = pd.Series("clear", index=df.index)
        condition.loc[precipitation.fillna(0) > 0] = "rain"
        condition.loc[snow > 0] = "snow"

    location = _series(
        df,
        ["location", "name", "station_name", "station"],
        default="New York City",
        field_name="location",
    ).fillna("New York City").astype(str)
    normalized_timestamp = timestamps.dt.floor("h")

    return pd.DataFrame(
        {
            "date": normalized_timestamp.dt.date,
            "hour": normalized_timestamp.dt.hour,
            "location": location,
            "weather_condition": condition,
            "temp": temp,
            "precipitation": precipitation.fillna(0),
            "wind": wind.fillna(0),
            "timestamp": normalized_timestamp,
            "temperature_f": temp,
            "precipitation_in": precipitation.fillna(0),
        }
    )


def normalize_transit_data(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize common transit delay exports to the UrbanFlow delay schema."""
    timestamp = _series(
        df,
        ["timestamp", "date_time", "datetime", "event_time", "date"],
        required=True,
        field_name="transit timestamp",
    )
    delay = _series(
        df,
        ["delay_minutes", "delay", "delay_min", "minutes_delayed"],
        required=True,
        field_name="delay minutes",
    )
    route = _series(
        df,
        ["route", "route_id", "line", "service"],
        default="Unknown",
        field_name="route",
    )
    zone = _series(
        df,
        ["zone", "location", "station", "borough"],
        default="Unknown",
        field_name="zone",
    )
    incidents = _series(
        df,
        ["incident_count", "incidents"],
        default=0,
        field_name="incident count",
    )

    return pd.DataFrame(
        {
            "route": route.fillna("Unknown").astype(str).str.strip(),
            "zone": zone.fillna("Unknown").astype(str).str.strip(),
            "delay_minutes": pd.to_numeric(delay, errors="coerce"),
            "timestamp": pd.to_datetime(timestamp, errors="coerce"),
            "incident_count": pd.to_numeric(incidents, errors="coerce").fillna(0),
        }
    )
