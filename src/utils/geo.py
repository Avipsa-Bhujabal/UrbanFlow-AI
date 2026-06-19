from __future__ import annotations

import hashlib
import warnings

import numpy as np
import pandas as pd


NYC_ZONE_CENTROIDS = {
    "Midtown": (40.7549, -73.9840),
    "Financial District": (40.7075, -74.0113),
    "Upper East Side": (40.7736, -73.9566),
    "Williamsburg": (40.7081, -73.9571),
    "Astoria": (40.7644, -73.9235),
    "Harlem": (40.8116, -73.9465),
    "Long Island City": (40.7447, -73.9485),
    "JFK Airport": (40.6413, -73.7781),
    "Laguardia Airport": (40.7769, -73.8740),
    "LaGuardia Airport": (40.7769, -73.8740),
    "Chelsea": (40.7465, -74.0014),
    "Unknown": (40.7128, -74.0060),
}

_warned_about_h3 = False


def zone_centroid(zone: object) -> tuple[float, float]:
    zone_name = str(zone).strip() or "Unknown"
    if zone_name in NYC_ZONE_CENTROIDS:
        return NYC_ZONE_CENTROIDS[zone_name]

    digest = hashlib.sha256(zone_name.encode("utf-8")).digest()
    latitude_fraction = int.from_bytes(digest[:4], "big") / (2**32 - 1)
    longitude_fraction = int.from_bytes(digest[4:8], "big") / (2**32 - 1)
    latitude = 40.57 + latitude_fraction * 0.31
    longitude = -74.05 + longitude_fraction * 0.30
    return round(latitude, 6), round(longitude, 6)


def ensure_trip_coordinates(df: pd.DataFrame) -> pd.DataFrame:
    result = df.copy()
    coordinate_pairs = [
        ("pickup_zone", "pickup_latitude", "pickup_longitude"),
        ("dropoff_zone", "dropoff_latitude", "dropoff_longitude"),
    ]
    for zone_column, latitude_column, longitude_column in coordinate_pairs:
        latitude = pd.to_numeric(
            result.get(latitude_column, pd.Series(np.nan, index=result.index)), errors="coerce"
        )
        longitude = pd.to_numeric(
            result.get(longitude_column, pd.Series(np.nan, index=result.index)), errors="coerce"
        )
        invalid = latitude.isna() | longitude.isna() | ~latitude.between(40.45, 41.0) | ~longitude.between(-74.3, -73.65)
        if invalid.any():
            fallback = result.loc[invalid, zone_column].map(zone_centroid)
            latitude.loc[invalid] = fallback.map(lambda point: point[0])
            longitude.loc[invalid] = fallback.map(lambda point: point[1])
        result[latitude_column] = latitude
        result[longitude_column] = longitude
    return result


def coordinates_to_h3(latitude: float, longitude: float, resolution: int) -> str:
    global _warned_about_h3
    try:
        import h3

        if hasattr(h3, "latlng_to_cell"):
            return str(h3.latlng_to_cell(float(latitude), float(longitude), resolution))
        return str(h3.geo_to_h3(float(latitude), float(longitude), resolution))
    except ImportError:
        if not _warned_about_h3:
            warnings.warn(
                "Optional 'h3' dependency is not installed; using deterministic NYC grid cells. "
                "Install requirements-gis.txt for native H3 indexes.",
                RuntimeWarning,
                stacklevel=2,
            )
            _warned_about_h3 = True
        scale = 2 ** max(1, min(resolution, 15) - 1)
        lat_bin = round((float(latitude) - 40.45) * scale)
        lon_bin = round((float(longitude) + 74.30) * scale)
        return f"grid_r{resolution}_{lat_bin}_{lon_bin}"
