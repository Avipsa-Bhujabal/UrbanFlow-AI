from __future__ import annotations

import pandas as pd
import pytest

from src.config import get_h3_resolution
from src.features.geospatial import add_h3_indexes, build_geospatial_gold_tables
from src.utils.geo import ensure_trip_coordinates


def _sample_trips() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "trip_id": [1, 2, 3],
            "pickup_zone": ["Midtown", "Midtown", "Chelsea"],
            "dropoff_zone": ["Chelsea", "Financial District", "Midtown"],
            "pickup_latitude": [40.7549, 40.7551, 40.7465],
            "pickup_longitude": [-73.9840, -73.9838, -74.0014],
            "dropoff_latitude": [40.7465, 40.7075, 40.7549],
            "dropoff_longitude": [-74.0014, -74.0113, -73.9840],
            "trip_duration_min": [18.0, 26.0, 20.0],
            "congestion_score": [12.0, 20.0, 14.0],
            "fare_amount": [16.0, 25.0, 18.0],
        }
    )


def test_coordinate_fallback_uses_realistic_nyc_centroids():
    trips = pd.DataFrame(
        {
            "pickup_zone": ["TLC Zone 161"],
            "dropoff_zone": ["Midtown"],
        }
    )

    result = ensure_trip_coordinates(trips)

    assert 40.45 <= result.loc[0, "pickup_latitude"] <= 41.0
    assert -74.3 <= result.loc[0, "pickup_longitude"] <= -73.65
    assert result.loc[0, "dropoff_latitude"] == pytest.approx(40.7549)


def test_h3_generation_adds_pickup_and_dropoff_cells():
    result = add_h3_indexes(_sample_trips(), resolution=8)

    assert result["pickup_h3"].notna().all()
    assert result["dropoff_h3"].notna().all()
    assert result["pickup_h3"].str.len().gt(5).all()
    assert get_h3_resolution(8) == 8


def test_geospatial_gold_tables_have_expected_contracts():
    features = add_h3_indexes(_sample_trips(), resolution=8)

    tables = build_geospatial_gold_tables(features, resolution=8)

    assert set(tables) == {
        "gold_h3_demand",
        "gold_zone_heatmap",
        "gold_congestion_hotspots",
        "gold_od_flows",
    }
    assert int(tables["gold_h3_demand"]["demand"].sum()) == 3
    assert int(tables["gold_zone_heatmap"]["demand"].sum()) == 3
    assert int(tables["gold_od_flows"]["trip_count"].sum()) == 3
    assert {"h3_cell", "latitude", "longitude", "congestion_score"}.issubset(
        tables["gold_congestion_hotspots"].columns
    )
