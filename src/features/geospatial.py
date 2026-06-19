from __future__ import annotations

import math
import warnings
from pathlib import Path

import pandas as pd

from src.config import get_h3_resolution
from src.utils.geo import coordinates_to_h3, ensure_trip_coordinates


def add_h3_indexes(df: pd.DataFrame, resolution: int | str | None = None) -> pd.DataFrame:
    result = ensure_trip_coordinates(df)
    h3_resolution = get_h3_resolution(resolution)
    result["pickup_h3"] = [
        coordinates_to_h3(lat, lon, h3_resolution)
        for lat, lon in zip(result["pickup_latitude"], result["pickup_longitude"])
    ]
    result["dropoff_h3"] = [
        coordinates_to_h3(lat, lon, h3_resolution)
        for lat, lon in zip(result["dropoff_latitude"], result["dropoff_longitude"])
    ]
    return result


def build_geospatial_gold_tables(
    features: pd.DataFrame, resolution: int | str | None = None
) -> dict[str, pd.DataFrame]:
    trips = features.copy()
    if "pickup_h3" not in trips.columns or "dropoff_h3" not in trips.columns:
        trips = add_h3_indexes(trips, resolution)

    h3_demand = (
        trips.groupby("pickup_h3", as_index=False)
        .agg(
            pickup_latitude=("pickup_latitude", "mean"),
            pickup_longitude=("pickup_longitude", "mean"),
            demand=("trip_id", "count"),
            avg_trip_duration=("trip_duration_min", "mean"),
            congestion_score=("congestion_score", "mean"),
        )
        .sort_values(["demand", "congestion_score"], ascending=False)
    )

    zone_heatmap = (
        trips.groupby("pickup_zone", as_index=False)
        .agg(
            latitude=("pickup_latitude", "mean"),
            longitude=("pickup_longitude", "mean"),
            demand=("trip_id", "count"),
            avg_trip_duration=("trip_duration_min", "mean"),
            congestion_score=("congestion_score", "mean"),
        )
        .sort_values("demand", ascending=False)
    )

    congestion_hotspots = h3_demand.rename(
        columns={"pickup_h3": "h3_cell", "pickup_latitude": "latitude", "pickup_longitude": "longitude"}
    ).sort_values(["congestion_score", "demand"], ascending=False)

    od_flows = (
        trips.groupby(["pickup_h3", "dropoff_h3", "pickup_zone", "dropoff_zone"], as_index=False)
        .agg(
            pickup_latitude=("pickup_latitude", "mean"),
            pickup_longitude=("pickup_longitude", "mean"),
            dropoff_latitude=("dropoff_latitude", "mean"),
            dropoff_longitude=("dropoff_longitude", "mean"),
            trip_count=("trip_id", "count"),
            avg_trip_duration=("trip_duration_min", "mean"),
            avg_fare=("fare_amount", "mean"),
        )
        .sort_values("trip_count", ascending=False)
    )

    return {
        "gold_h3_demand": h3_demand.round(6),
        "gold_zone_heatmap": zone_heatmap.round(6),
        "gold_congestion_hotspots": congestion_hotspots.round(6),
        "gold_od_flows": od_flows.round(6),
    }


def export_folium_maps(tables: dict[str, pd.DataFrame], maps_dir: Path) -> dict[str, Path]:
    try:
        import folium
        from folium.plugins import HeatMap
    except ImportError:
        warnings.warn(
            "Optional 'folium' dependency is not installed; geospatial tables were created but HTML maps were skipped. "
            "Install requirements-gis.txt to export maps.",
            RuntimeWarning,
            stacklevel=2,
        )
        return {}

    maps_dir.mkdir(parents=True, exist_ok=True)
    center = [40.7128, -74.0060]
    outputs: dict[str, Path] = {}

    demand = tables["gold_zone_heatmap"]
    demand_map = folium.Map(location=center, zoom_start=11, tiles="CartoDB positron")
    HeatMap(
        demand[["latitude", "longitude", "demand"]].values.tolist(),
        radius=24,
        blur=18,
        min_opacity=0.35,
    ).add_to(demand_map)
    demand_path = maps_dir / "demand_heatmap.html"
    demand_map.save(str(demand_path))
    outputs["demand_heatmap"] = demand_path

    hotspots = tables["gold_congestion_hotspots"].head(100)
    hotspot_map = folium.Map(location=center, zoom_start=11, tiles="CartoDB positron")
    maximum = max(float(hotspots["congestion_score"].max()), 1.0) if not hotspots.empty else 1.0
    for row in hotspots.itertuples(index=False):
        severity = min(float(row.congestion_score) / maximum, 1.0)
        color = "#b91c1c" if severity >= 0.66 else "#f97316" if severity >= 0.33 else "#eab308"
        folium.CircleMarker(
            location=[row.latitude, row.longitude],
            radius=max(4, min(16, math.sqrt(float(row.demand)) + 3)),
            color=color,
            fill=True,
            fill_opacity=0.7,
            tooltip=f"{row.h3_cell}: congestion {row.congestion_score:.2f}, demand {int(row.demand)}",
        ).add_to(hotspot_map)
    hotspot_path = maps_dir / "congestion_hotspots.html"
    hotspot_map.save(str(hotspot_path))
    outputs["congestion_hotspots"] = hotspot_path

    flows = tables["gold_od_flows"].head(100)
    flow_map = folium.Map(location=center, zoom_start=11, tiles="CartoDB positron")
    maximum_trips = max(int(flows["trip_count"].max()), 1) if not flows.empty else 1
    for row in flows.itertuples(index=False):
        folium.PolyLine(
            locations=[
                [row.pickup_latitude, row.pickup_longitude],
                [row.dropoff_latitude, row.dropoff_longitude],
            ],
            weight=1 + 7 * float(row.trip_count) / maximum_trips,
            color="#2563eb",
            opacity=0.45,
            tooltip=f"{row.pickup_zone} to {row.dropoff_zone}: {int(row.trip_count)} trips",
        ).add_to(flow_map)
    flow_path = maps_dir / "od_flows.html"
    flow_map.save(str(flow_path))
    outputs["od_flows"] = flow_path
    return outputs
