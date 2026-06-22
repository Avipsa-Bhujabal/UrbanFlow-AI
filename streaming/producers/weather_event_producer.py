from __future__ import annotations

import argparse
import json
import logging
import time
import uuid

import numpy as np

from streaming.producers.taxi_event_producer import utc_timestamp


LOGGER = logging.getLogger("urbanflow.streaming.weather_producer")
DEFAULT_TOPIC = "weather_events_live"
WEATHER_CONDITIONS = ["clear", "cloudy", "rain", "snow", "fog"]


def create_weather_event(rng: np.random.Generator | None = None) -> dict[str, object]:
    rng = rng or np.random.default_rng()
    condition = str(rng.choice(WEATHER_CONDITIONS, p=[0.45, 0.28, 0.17, 0.04, 0.06]))
    precipitation = float(rng.gamma(1.2, 0.08)) if condition in {"rain", "snow"} else 0.0
    return {
        "event_id": str(uuid.uuid4()),
        "event_type": "weather",
        "location": "New York City",
        "weather_condition": condition,
        "temperature_f": round(float(np.clip(rng.normal(52, 14), 5, 100)), 2),
        "precipitation_in": round(precipitation, 3),
        "wind_mph": round(float(np.clip(rng.normal(8, 4), 0, 35)), 2),
        "event_timestamp": utc_timestamp(),
    }


def run_producer(
    bootstrap_servers: str = "localhost:19092",
    topic: str = DEFAULT_TOPIC,
    interval_seconds: float = 10.0,
    count: int = 0,
    seed: int | None = None,
) -> None:
    try:
        from confluent_kafka import Producer
    except ImportError as exc:
        raise RuntimeError("Install requirements-streaming.txt to run Kafka producers") from exc

    producer = Producer({"bootstrap.servers": bootstrap_servers, "client.id": "urbanflow-weather-producer"})
    rng = np.random.default_rng(seed)
    produced = 0
    LOGGER.info("Publishing weather events to %s on %s", topic, bootstrap_servers)
    try:
        while count <= 0 or produced < count:
            event = create_weather_event(rng)
            producer.produce(topic, key="New York City", value=json.dumps(event).encode("utf-8"))
            producer.poll(0)
            produced += 1
            LOGGER.info("Published weather event %s: %s", event["event_id"], event["weather_condition"])
            time.sleep(max(interval_seconds, 0))
    except KeyboardInterrupt:
        LOGGER.info("Weather producer interrupted after %s events", produced)
    finally:
        producer.flush(10)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Publish synthetic UrbanFlow weather events to Kafka/Redpanda.")
    parser.add_argument("--bootstrap-servers", default="localhost:19092")
    parser.add_argument("--topic", default=DEFAULT_TOPIC)
    parser.add_argument("--interval", type=float, default=10.0)
    parser.add_argument("--count", type=int, default=0)
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s")
    run_producer(args.bootstrap_servers, args.topic, args.interval, args.count, args.seed)
