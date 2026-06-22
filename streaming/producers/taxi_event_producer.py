from __future__ import annotations

import argparse
import json
import logging
import time
import uuid
from datetime import datetime, timezone

import numpy as np

from src.ingestion.synthetic_data import ZONES
from src.utils.geo import zone_centroid


LOGGER = logging.getLogger("urbanflow.streaming.taxi_producer")
DEFAULT_TOPIC = "taxi_trips_live"


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def create_taxi_event(rng: np.random.Generator | None = None) -> dict[str, object]:
    rng = rng or np.random.default_rng()
    pickup_zone = str(rng.choice(ZONES))
    dropoff_zone = str(rng.choice(ZONES))
    pickup_latitude, pickup_longitude = zone_centroid(pickup_zone)
    dropoff_latitude, dropoff_longitude = zone_centroid(dropoff_zone)
    trip_distance = float(np.clip(rng.gamma(shape=2.2, scale=2.0), 0.4, 25.0))
    passenger_count = int(rng.integers(1, 5))
    fare_amount = float(np.clip(4.5 + trip_distance * 3.25 + rng.normal(5, 2.5), 5, 150))

    return {
        "event_id": str(uuid.uuid4()),
        "event_type": "taxi_trip",
        "pickup_zone": pickup_zone,
        "dropoff_zone": dropoff_zone,
        "pickup_latitude": round(pickup_latitude + float(rng.normal(0, 0.0025)), 6),
        "pickup_longitude": round(pickup_longitude + float(rng.normal(0, 0.0030)), 6),
        "dropoff_latitude": round(dropoff_latitude + float(rng.normal(0, 0.0025)), 6),
        "dropoff_longitude": round(dropoff_longitude + float(rng.normal(0, 0.0030)), 6),
        "passenger_count": passenger_count,
        "fare_amount": round(fare_amount, 2),
        "trip_distance": round(trip_distance, 2),
        "event_timestamp": utc_timestamp(),
    }


def _delivery_report(error, message) -> None:
    if error is not None:
        LOGGER.error("Taxi event delivery failed: %s", error)
    else:
        LOGGER.debug("Delivered taxi event to %s[%s]", message.topic(), message.partition())


def run_producer(
    bootstrap_servers: str = "localhost:19092",
    topic: str = DEFAULT_TOPIC,
    interval_seconds: float = 1.0,
    count: int = 0,
    seed: int | None = None,
) -> None:
    try:
        from confluent_kafka import Producer
    except ImportError as exc:
        raise RuntimeError("Install requirements-streaming.txt to run Kafka producers") from exc

    producer = Producer({"bootstrap.servers": bootstrap_servers, "client.id": "urbanflow-taxi-producer"})
    rng = np.random.default_rng(seed)
    produced = 0
    LOGGER.info("Publishing taxi events to %s on %s", topic, bootstrap_servers)
    try:
        while count <= 0 or produced < count:
            event = create_taxi_event(rng)
            producer.produce(
                topic,
                key=str(event["pickup_zone"]),
                value=json.dumps(event).encode("utf-8"),
                on_delivery=_delivery_report,
            )
            producer.poll(0)
            produced += 1
            LOGGER.info("Published taxi event %s for %s", event["event_id"], event["pickup_zone"])
            time.sleep(max(interval_seconds, 0))
    except KeyboardInterrupt:
        LOGGER.info("Taxi producer interrupted after %s events", produced)
    finally:
        producer.flush(10)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Publish synthetic UrbanFlow taxi events to Kafka/Redpanda.")
    parser.add_argument("--bootstrap-servers", default="localhost:19092")
    parser.add_argument("--topic", default=DEFAULT_TOPIC)
    parser.add_argument("--interval", type=float, default=1.0)
    parser.add_argument("--count", type=int, default=0, help="Number of events; 0 runs continuously.")
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s")
    run_producer(args.bootstrap_servers, args.topic, args.interval, args.count, args.seed)
