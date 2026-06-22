from __future__ import annotations

import argparse
import json
import sys
import time
import uuid
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from streaming.producers.taxi_event_producer import create_taxi_event


REQUIRED_TOPICS = {"taxi_trips_live", "weather_events_live", "transit_delays_live"}


def main(bootstrap_servers: str) -> None:
    try:
        from confluent_kafka import Consumer, Producer
        from confluent_kafka.admin import AdminClient
    except ImportError as exc:
        raise RuntimeError("Install requirements-streaming.txt before running the Kafka smoke test") from exc

    metadata = AdminClient({"bootstrap.servers": bootstrap_servers}).list_topics(timeout=10)
    missing = REQUIRED_TOPICS - set(metadata.topics)
    if missing:
        raise RuntimeError(f"Missing required Kafka topics: {sorted(missing)}")

    group_id = f"urbanflow-smoke-{uuid.uuid4()}"
    consumer = Consumer(
        {
            "bootstrap.servers": bootstrap_servers,
            "group.id": group_id,
            "auto.offset.reset": "latest",
        }
    )
    producer = Producer({"bootstrap.servers": bootstrap_servers, "client.id": "urbanflow-smoke"})
    consumer.subscribe(["taxi_trips_live"])
    consumer.poll(1.0)

    event = create_taxi_event()
    producer.produce(
        "taxi_trips_live",
        key=str(event["pickup_zone"]),
        value=json.dumps(event).encode("utf-8"),
    )
    producer.flush(10)

    deadline = time.monotonic() + 15
    received = None
    try:
        while time.monotonic() < deadline:
            message = consumer.poll(1.0)
            if message is None or message.error():
                continue
            candidate = json.loads(message.value().decode("utf-8"))
            if candidate.get("event_id") == event["event_id"]:
                received = candidate
                break
    finally:
        consumer.close()

    if received is None:
        raise RuntimeError("Kafka smoke event was not consumed within 15 seconds")
    print(f"Kafka round-trip smoke test passed for event {received['event_id']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Verify UrbanFlow Kafka topics and one event round trip.")
    parser.add_argument("--bootstrap-servers", default="localhost:19092")
    args = parser.parse_args()
    main(args.bootstrap_servers)
