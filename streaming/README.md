# UrbanFlow AI Streaming Layer

The streaming layer is an optional real-time simulation built on Kafka-compatible Redpanda. It runs independently from the bronze/silver/gold batch pipeline and writes small serving snapshots for FastAPI and Streamlit.

## Architecture

```text
Taxi producer --------> taxi_trips_live -----+
Weather producer -----> weather_events_live --+--> mobility consumer
Transit producer -----> transit_delays_live --+         |
                                                       +--> live demand CSV
                                                       +--> live congestion CSV
                                                       +--> live H3 demand CSV
                                                       +--> latest events JSON
                                                                  |
                                                         FastAPI / Streamlit
```

The consumer keeps in-memory aggregates for the current demo session and atomically replaces output files under `outputs/streaming/`. The batch pipeline never imports Kafka and continues to work when Redpanda and streaming dependencies are absent.

## Topics

| Topic | Producer | Purpose |
| --- | --- | --- |
| `taxi_trips_live` | `taxi_event_producer.py` | Taxi demand, fare, distance, coordinates, and H3 demand |
| `weather_events_live` | `weather_event_producer.py` | Current weather context and latest-event feed |
| `transit_delays_live` | `transit_delay_producer.py` | Zone/route delay pressure for live congestion |

## Windows Prerequisites

- Docker Desktop with the WSL 2 backend
- Docker Compose v2
- Python environment with the base project requirements

Install only the optional streaming client:

```powershell
python -m pip install -r requirements-streaming.txt
```

## Start Redpanda

From the repository root:

```powershell
docker compose -f docker-compose.streaming.yml up -d
```

The one-shot `topic-init` service creates all three topics. Verify them:

```powershell
docker compose -f docker-compose.streaming.yml exec redpanda rpk topic list --brokers localhost:9092
```

Open Redpanda Console at `http://localhost:8081`.

## Run the Consumer and Producers

Open separate PowerShell windows in the repository root.

Start the consumer first:

```powershell
python -m streaming.consumers.mobility_event_consumer
```

Start live taxi events:

```powershell
python -m streaming.producers.taxi_event_producer --interval 1
```

Start weather events:

```powershell
python -m streaming.producers.weather_event_producer --interval 10
```

Start transit delays:

```powershell
python -m streaming.producers.transit_delay_producer --interval 5
```

Use `Ctrl+C` to stop any producer or consumer cleanly. For finite demo runs, pass `--count`, for example:

```powershell
python -m streaming.producers.taxi_event_producer --count 100 --interval 0.2 --seed 42
```

## View Live Analytics

Start the existing services if they are not already running:

```powershell
uvicorn src.api.main:app --reload --port 8000
streamlit run src/dashboard/app.py
```

Open:

- Streamlit Live Mobility page: `http://localhost:8501`
- FastAPI Swagger: `http://localhost:8000/docs`
- Redpanda Console: `http://localhost:8081`

Live endpoints:

- `GET /live/demand`
- `GET /live/congestion`
- `GET /live/events/latest`

Generated snapshots:

```text
outputs/streaming/live_demand_by_zone.csv
outputs/streaming/live_congestion_by_zone.csv
outputs/streaming/live_h3_demand.csv
outputs/streaming/latest_events.json
```

## Smoke Tests

Run the broker-free event and aggregation test:

```powershell
python streaming/smoke_tests/smoke_test_events.py
```

With Redpanda running, verify topic creation and a real produce/consume round trip:

```powershell
python streaming/smoke_tests/smoke_test_kafka.py --bootstrap-servers localhost:19092
```

The normal automated suite remains broker-free:

```powershell
pytest
```

## Stop and Reset

Stop services while preserving topic data:

```powershell
docker compose -f docker-compose.streaming.yml down
```

Delete the local Redpanda volume only when a full reset is intended:

```powershell
docker compose -f docker-compose.streaming.yml down -v
```

Live snapshots are ignored by Git and can be removed independently without affecting batch outputs.
