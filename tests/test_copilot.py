from __future__ import annotations

import urllib.error

import pandas as pd
from fastapi.testclient import TestClient

import src.api.main as api_main
from src.copilot import CopilotService


def _write_gold_fixtures(directory) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        [
            {"pickup_zone": "Midtown", "demand_by_zone": 120},
            {"pickup_zone": "Chelsea", "demand_by_zone": 80},
            {"pickup_zone": "Harlem", "demand_by_zone": 40},
        ]
    ).to_csv(directory / "demand_by_zone.csv", index=False)

    hourly_rows = []
    timestamps = pd.date_range("2026-01-01", periods=48, freq="h")
    for index, timestamp in enumerate(timestamps):
        for zone in ["Midtown", "Chelsea"]:
            recent = index >= 24
            hourly_rows.append(
                {
                    "pickup_hour_ts": timestamp,
                    "pickup_zone": zone,
                    "demand": 8 if recent else 5,
                    "congestion_score": (14 if zone == "Midtown" else 10) if recent else 7,
                    "rush_hour_flag": int(timestamp.hour in [7, 8, 9, 16, 17, 18, 19]),
                }
            )
    pd.DataFrame(hourly_rows).to_csv(directory / "demand_hourly.csv", index=False)

    pd.DataFrame(
        [
            {"trip_id": 1, "weather_condition": "clear", "trip_duration_min": 18},
            {"trip_id": 2, "weather_condition": "rain", "trip_duration_min": 31},
            {"trip_id": 3, "weather_condition": "rain", "trip_duration_min": 29},
            {"trip_id": 4, "weather_condition": "snow", "trip_duration_min": 40},
        ]
    ).to_csv(directory / "feature_table.csv", index=False)

    pd.DataFrame(
        [
            {"h3_cell": "cell-a", "latitude": 40.75, "longitude": -73.98, "demand": 12, "congestion_score": 18.5},
            {"h3_cell": "cell-b", "latitude": 40.71, "longitude": -74.01, "demand": 8, "congestion_score": 15.2},
        ]
    ).to_csv(directory / "gold_congestion_hotspots.csv", index=False)


def test_local_copilot_answers_supported_gold_questions(tmp_path, monkeypatch):
    _write_gold_fixtures(tmp_path)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    copilot = CopilotService(powerbi_dir=tmp_path, provider="auto")

    demand = copilot.ask("Which zones have the highest demand?", 2)
    congestion = copilot.ask("Why is congestion increasing?", 2)
    weather = copilot.ask("Which weather condition affects trip duration most?", 2)
    hotspots = copilot.ask("What are the top congestion hotspots?", 2)

    assert demand.provider == "local_rules"
    assert "Midtown" in demand.answer and "120" in demand.answer
    assert "increased" in congestion.answer and "not proof of causation" in congestion.answer
    assert "snow" in weather.answer and "descriptive" in weather.answer
    assert "cell-a" in hotspots.answer and hotspots.sources == ["gold_congestion_hotspots.csv"]


def test_provider_error_falls_back_to_local_rules(tmp_path, monkeypatch):
    _write_gold_fixtures(tmp_path)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-sent")
    copilot = CopilotService(powerbi_dir=tmp_path, provider="openai")
    monkeypatch.setattr(
        copilot,
        "_ask_openai",
        lambda question, local: (_ for _ in ()).throw(urllib.error.URLError("offline")),
    )

    response = copilot.ask("Which zones have the highest demand?", 1)

    assert response.provider == "local_rules"
    assert "Midtown" in response.answer


def test_copilot_api_endpoint(tmp_path, monkeypatch):
    _write_gold_fixtures(tmp_path)
    copilot = CopilotService(powerbi_dir=tmp_path, provider="local")
    monkeypatch.setattr(api_main, "_copilot", lambda: copilot)
    client = TestClient(api_main.app)

    response = client.post(
        "/copilot/ask",
        json={"question": "Which zones have the highest demand?", "max_results": 2},
    )

    assert response.status_code == 200
    assert response.json()["provider"] == "local_rules"
    assert response.json()["sources"] == ["demand_by_zone.csv"]
