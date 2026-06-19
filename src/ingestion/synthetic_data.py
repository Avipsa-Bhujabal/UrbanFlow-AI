from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from src.utils.paths import RAW_DIR, ensure_directories
from src.utils.geo import zone_centroid


ZONES = [
    "Midtown",
    "Financial District",
    "Upper East Side",
    "Williamsburg",
    "Astoria",
    "Harlem",
    "Long Island City",
    "JFK Airport",
    "LaGuardia Airport",
    "Chelsea",
]

WEATHER_CONDITIONS = ["clear", "cloudy", "rain", "snow", "fog"]


def generate_sample_data(raw_dir: Path = RAW_DIR, rows: int = 2500, seed: int = 42) -> dict[str, Path]:
    ensure_directories()
    rng = np.random.default_rng(seed)
    start = pd.Timestamp("2025-01-01")
    pickup_times = start + pd.to_timedelta(rng.integers(0, 60 * 24 * 30, rows), unit="m")
    pickup_times = pd.Series(pickup_times).sort_values(ignore_index=True)

    pickup_zones = rng.choice(ZONES, size=rows, p=[0.16, 0.12, 0.1, 0.1, 0.08, 0.08, 0.08, 0.1, 0.08, 0.1])
    dropoff_zones = rng.choice(ZONES, size=rows)
    hours = pickup_times.dt.hour.to_numpy()
    rush = np.isin(hours, [7, 8, 9, 16, 17, 18, 19])
    airport = np.isin(pickup_zones, ["JFK Airport", "LaGuardia Airport"])

    distance = np.clip(rng.gamma(shape=2.2, scale=2.1, size=rows) + airport * 4.0, 0.4, 28)
    duration = np.clip(distance * rng.normal(5.8, 1.1, rows) + rush * rng.normal(12, 4, rows), 4, 130)
    fare = np.clip(4.5 + distance * 3.1 + duration * 0.32 + airport * 12 + rng.normal(0, 4, rows), 5, 180)
    pickup_centroids = np.array([zone_centroid(zone) for zone in pickup_zones])
    dropoff_centroids = np.array([zone_centroid(zone) for zone in dropoff_zones])

    taxi = pd.DataFrame(
        {
            "trip_id": np.arange(1, rows + 1),
            "pickup_datetime": pickup_times,
            "dropoff_datetime": pickup_times + pd.to_timedelta(duration.round(1), unit="m"),
            "pickup_zone": pickup_zones,
            "dropoff_zone": dropoff_zones,
            "pickup_latitude": pickup_centroids[:, 0] + rng.normal(0, 0.0025, rows),
            "pickup_longitude": pickup_centroids[:, 1] + rng.normal(0, 0.0030, rows),
            "dropoff_latitude": dropoff_centroids[:, 0] + rng.normal(0, 0.0025, rows),
            "dropoff_longitude": dropoff_centroids[:, 1] + rng.normal(0, 0.0030, rows),
            "passenger_count": rng.integers(1, 5, rows),
            "trip_distance": distance.round(2),
            "fare_amount": fare.round(2),
        }
    )

    hourly = pd.date_range(pickup_times.min().floor("h"), pickup_times.max().ceil("h"), freq="h")
    weather = pd.DataFrame({"timestamp": hourly})
    weather["temperature_f"] = 38 + 18 * np.sin(np.linspace(0, 6, len(hourly))) + rng.normal(0, 5, len(hourly))
    weather["precipitation_in"] = np.where(rng.random(len(hourly)) > 0.78, rng.gamma(1.2, 0.08, len(hourly)), 0)
    weather["weather_condition"] = rng.choice(WEATHER_CONDITIONS, len(hourly), p=[0.45, 0.28, 0.17, 0.04, 0.06])

    delays = []
    for ts in hourly:
        for zone in ZONES:
            base = 4 + (zone in ["Midtown", "Financial District", "JFK Airport", "LaGuardia Airport"]) * 5
            peak = ts.hour in [7, 8, 9, 16, 17, 18, 19]
            delays.append(
                {
                    "timestamp": ts,
                    "zone": zone,
                    "delay_minutes": round(max(0, rng.normal(base + peak * 7, 3)), 2),
                    "incident_count": int(rng.poisson(0.4 + peak * 0.5)),
                }
            )
    delay_df = pd.DataFrame(delays)

    paths = {
        "taxi": raw_dir / "sample_taxi_trips.csv",
        "weather": raw_dir / "sample_weather.csv",
        "delays": raw_dir / "sample_transit_delays.csv",
    }
    taxi.to_csv(paths["taxi"], index=False)
    weather.to_csv(paths["weather"], index=False)
    delay_df.to_csv(paths["delays"], index=False)
    return paths


if __name__ == "__main__":
    created = generate_sample_data()
    for name, path in created.items():
        print(f"{name}: {path}")
