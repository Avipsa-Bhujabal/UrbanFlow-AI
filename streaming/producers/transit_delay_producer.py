from __future__ import annotations

import argparse
import json
import logging
import time
import uuid

import numpy as np

from src.ingestion.synthetic_data import ZONES
from streaming.producers.taxi_event_producer import utc_timestamp


LOGGER = logging.getLogger("urbanflow.streaming.transit_producer")
DEFAULT_TOPIC = "transit_delays_live"
ROUTES = ["A", "C", "E", "1", "2", "4", "5", "7", "L", "N", "Q", "R"]


def create_transit_delay_event(rng: np.random.Generator | None = None) -> dict[str, object]:
    rng = rng or np.random.default_rng()
    return {
        "event_id": str(uuid.uuid4()),
        "event_type": "transit_delay",
        "route": str(rng.choice(ROUTES)),
        "zone": str(rng.choice(ZONES)),
        "delay_minutes": round(float(np.clip(rng.gamma(2.0, 3.0), 0, 45)), 2),
        "event_timestamp": utc_timestamp(),
    }


def run_producer(
    bootstrap_servers: str = "localhost:19092",
    topic: str = DEFAULT_TOPIC,
    interval_seconds: float = 5.0,
    count: int = 0,
    seed: int | None = None,
) -> None:
    try:
        from confluent_kafka import Producer
    except ImportError as exc:
        raise RuntimeError("Install requirements-streaming.txt to run Kafka producers") from exc

    producer = Producer({"bootstrap.servers": bootstrap_servers, "client.id": "urbanflow-transit-producer"})
    rng = np.random.default_rng(seed)
    produced = 0
    LOGGER.info("Publishing transit delay events to %s on %s", topic, bootstrap_servers)
    try:
        while count <= 0 or produced < count:
            event = create_transit_delay_event(rng)
            producer.produce(topic, key=str(event["zone"]), value=json.dumps(event).encode("utf-8"))
            producer.poll(0)
            produced += 1
            LOGGER.info("Published transit delay %s for %s", event["delay_minutes"], event["zone"])
            time.sleep(max(interval_seconds, 0))
    except KeyboardInterrupt:
        LOGGER.info("Transit producer interrupted after %s events", produced)
    finally:
        producer.flush(10)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Publish synthetic UrbanFlow transit delay events.")
    parser.add_argument("--bootstrap-servers", default="localhost:19092")
    parser.add_argument("--topic", default=DEFAULT_TOPIC)
    parser.add_argument("--interval", type=float, default=5.0)
    parser.add_argument("--count", type=int, default=0)
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s")
    run_producer(args.bootstrap_servers, args.topic, args.interval, args.count, args.seed)
