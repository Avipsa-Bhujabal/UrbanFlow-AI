from __future__ import annotations

import json

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

import src.api.main as api_main
from streaming.consumers.mobility_event_consumer import MobilityAggregator
from streaming.producers.taxi_event_producer import create_taxi_event
from streaming.producers.transit_delay_producer import create_transit_delay_event
from streaming.producers.weather_event_producer import create_weather_event


def test_live_event_factories_have_expected_contracts():
    rng = np.random.default_rng(42)
    taxi = create_taxi_event(rng)
    weather = create_weather_event(rng)
    transit = create_transit_delay_event(rng)

    assert {
        "pickup_zone",
        "dropoff_zone",
        "pickup_latitude",
        "pickup_longitude",
        "passenger_count",
        "fare_amount",
        "trip_distance",
        "event_timestamp",
    }.issubset(taxi)
    assert taxi["event_type"] == "taxi_trip"
    assert weather["event_type"] == "weather"
    assert {"weather_condition", "temperature_f", "precipitation_in", "wind_mph"}.issubset(weather)
    assert transit["event_type"] == "transit_delay"
    assert {"route", "zone", "delay_minutes"}.issubset(transit)


def test_mobility_aggregator_generates_live_snapshots(tmp_path):
    rng = np.random.default_rng(7)
    aggregator = MobilityAggregator(output_dir=tmp_path, h3_resolution=8)
    for _ in range(12):
        aggregator.process_event("taxi_trips_live", create_taxi_event(rng))
    for _ in range(3):
        aggregator.process_event("weather_events_live", create_weather_event(rng))
    for _ in range(4):
        aggregator.process_event("transit_delays_live", create_transit_delay_event(rng))

    paths = aggregator.persist()

    assert int(pd.read_csv(paths["demand"])["demand"].sum()) == 12
    assert int(pd.read_csv(paths["h3_demand"])["demand"].sum()) == 12
    assert not pd.read_csv(paths["congestion"]).empty
    latest = json.loads(paths["latest_events"].read_text(encoding="utf-8"))
    assert latest["event_count"] == 19
    assert latest["events"][0]["topic"] in {
        "taxi_trips_live",
        "weather_events_live",
        "transit_delays_live",
    }


def test_live_api_endpoints_read_current_snapshots(tmp_path, monkeypatch):
    demand_path = tmp_path / "live_demand_by_zone.csv"
    congestion_path = tmp_path / "live_congestion_by_zone.csv"
    latest_path = tmp_path / "latest_events.json"
    pd.DataFrame([{"pickup_zone": "Midtown", "demand": 5}]).to_csv(demand_path, index=False)
    pd.DataFrame([{"zone": "Midtown", "congestion_score": 12.4}]).to_csv(congestion_path, index=False)
    latest_path.write_text(
        json.dumps(
            {
                "generated_at": "2026-06-21T12:00:00Z",
                "event_count": 1,
                "events": [{"event_id": "test-event", "event_type": "taxi_trip"}],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(api_main, "LIVE_DEMAND_PATH", demand_path)
    monkeypatch.setattr(api_main, "LIVE_CONGESTION_PATH", congestion_path)
    monkeypatch.setattr(api_main, "LATEST_EVENTS_PATH", latest_path)

    client = TestClient(api_main.app)
    assert client.get("/live/demand").json()[0]["demand"] == 5
    assert client.get("/live/congestion").json()[0]["congestion_score"] == 12.4
    assert client.get("/live/events/latest").json()["events"][0]["event_id"] == "test-event"
