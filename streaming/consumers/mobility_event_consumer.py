from __future__ import annotations

import argparse
import json
import logging
import os
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from src.config import get_h3_resolution
from src.utils.geo import coordinates_to_h3
from src.utils.paths import STREAMING_DIR


LOGGER = logging.getLogger("urbanflow.streaming.mobility_consumer")
TOPICS = ["taxi_trips_live", "weather_events_live", "transit_delays_live"]


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class MobilityAggregator:
    def __init__(
        self,
        output_dir: Path = STREAMING_DIR,
        h3_resolution: int | str | None = None,
        latest_event_limit: int = 100,
    ) -> None:
        self.output_dir = Path(output_dir)
        self.h3_resolution = get_h3_resolution(h3_resolution)
        self.latest_events: deque[dict[str, object]] = deque(maxlen=latest_event_limit)
        self.demand_by_zone: defaultdict[str, int] = defaultdict(int)
        self.distance_by_zone: defaultdict[str, float] = defaultdict(float)
        self.fare_by_zone: defaultdict[str, float] = defaultdict(float)
        self.delay_total_by_zone: defaultdict[str, float] = defaultdict(float)
        self.delay_count_by_zone: defaultdict[str, int] = defaultdict(int)
        self.h3_demand: defaultdict[str, int] = defaultdict(int)
        self.h3_coordinates: dict[str, tuple[float, float]] = {}
        self.last_updated = utc_timestamp()

    def process_event(self, topic: str, event: dict[str, object]) -> None:
        event_record = dict(event)
        event_record["topic"] = topic
        self.latest_events.appendleft(event_record)
        self.last_updated = utc_timestamp()

        if topic == "taxi_trips_live" or event.get("event_type") == "taxi_trip":
            self._process_taxi_event(event)
        elif topic == "transit_delays_live" or event.get("event_type") == "transit_delay":
            self._process_transit_event(event)
        elif topic == "weather_events_live" or event.get("event_type") == "weather":
            LOGGER.debug("Recorded weather event %s", event.get("event_id"))
        else:
            LOGGER.warning("Ignoring event from unknown topic/type: %s", topic)

    def _process_taxi_event(self, event: dict[str, object]) -> None:
        zone = str(event.get("pickup_zone", "Unknown"))
        latitude = float(event["pickup_latitude"])
        longitude = float(event["pickup_longitude"])
        distance = float(event.get("trip_distance", 0) or 0)
        fare = float(event.get("fare_amount", 0) or 0)
        h3_cell = coordinates_to_h3(latitude, longitude, self.h3_resolution)

        self.demand_by_zone[zone] += 1
        self.distance_by_zone[zone] += distance
        self.fare_by_zone[zone] += fare
        self.h3_demand[h3_cell] += 1
        self.h3_coordinates[h3_cell] = (latitude, longitude)

    def _process_transit_event(self, event: dict[str, object]) -> None:
        zone = str(event.get("zone", "Unknown"))
        delay = max(float(event.get("delay_minutes", 0) or 0), 0)
        self.delay_total_by_zone[zone] += delay
        self.delay_count_by_zone[zone] += 1

    def demand_frame(self) -> pd.DataFrame:
        rows = []
        for zone, demand in self.demand_by_zone.items():
            rows.append(
                {
                    "pickup_zone": zone,
                    "demand": demand,
                    "avg_trip_distance": round(self.distance_by_zone[zone] / demand, 3),
                    "avg_fare": round(self.fare_by_zone[zone] / demand, 2),
                    "last_updated": self.last_updated,
                }
            )
        return pd.DataFrame(
            rows,
            columns=["pickup_zone", "demand", "avg_trip_distance", "avg_fare", "last_updated"],
        ).sort_values("demand", ascending=False, ignore_index=True)

    def congestion_frame(self) -> pd.DataFrame:
        zones = set(self.demand_by_zone) | set(self.delay_total_by_zone)
        maximum_demand = max(self.demand_by_zone.values(), default=1)
        rows = []
        for zone in zones:
            demand = self.demand_by_zone[zone]
            delay_count = self.delay_count_by_zone[zone]
            average_delay = self.delay_total_by_zone[zone] / delay_count if delay_count else 0.0
            demand_pressure = 10 * demand / max(maximum_demand, 1)
            congestion_score = demand_pressure + 0.6 * average_delay
            rows.append(
                {
                    "zone": zone,
                    "demand": demand,
                    "avg_delay_minutes": round(average_delay, 2),
                    "congestion_score": round(congestion_score, 2),
                    "last_updated": self.last_updated,
                }
            )
        return pd.DataFrame(
            rows,
            columns=["zone", "demand", "avg_delay_minutes", "congestion_score", "last_updated"],
        ).sort_values("congestion_score", ascending=False, ignore_index=True)

    def h3_demand_frame(self) -> pd.DataFrame:
        rows = []
        for h3_cell, demand in self.h3_demand.items():
            latitude, longitude = self.h3_coordinates[h3_cell]
            rows.append(
                {
                    "pickup_h3": h3_cell,
                    "latitude": latitude,
                    "longitude": longitude,
                    "demand": demand,
                    "h3_resolution": self.h3_resolution,
                    "last_updated": self.last_updated,
                }
            )
        return pd.DataFrame(
            rows,
            columns=["pickup_h3", "latitude", "longitude", "demand", "h3_resolution", "last_updated"],
        ).sort_values("demand", ascending=False, ignore_index=True)

    @staticmethod
    def _atomic_csv(frame: pd.DataFrame, target: Path) -> None:
        temporary = target.with_suffix(target.suffix + ".tmp")
        frame.to_csv(temporary, index=False)
        os.replace(temporary, target)

    def persist(self) -> dict[str, Path]:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        paths = {
            "demand": self.output_dir / "live_demand_by_zone.csv",
            "congestion": self.output_dir / "live_congestion_by_zone.csv",
            "h3_demand": self.output_dir / "live_h3_demand.csv",
            "latest_events": self.output_dir / "latest_events.json",
        }
        self._atomic_csv(self.demand_frame(), paths["demand"])
        self._atomic_csv(self.congestion_frame(), paths["congestion"])
        self._atomic_csv(self.h3_demand_frame(), paths["h3_demand"])

        latest_payload = {
            "generated_at": self.last_updated,
            "event_count": len(self.latest_events),
            "events": list(self.latest_events),
        }
        temporary_json = paths["latest_events"].with_suffix(".json.tmp")
        temporary_json.write_text(json.dumps(latest_payload, indent=2), encoding="utf-8")
        os.replace(temporary_json, paths["latest_events"])
        LOGGER.info(
            "Persisted live snapshots: %s zones, %s congestion zones, %s H3 cells",
            len(self.demand_by_zone),
            len(set(self.demand_by_zone) | set(self.delay_total_by_zone)),
            len(self.h3_demand),
        )
        return paths


def run_consumer(
    bootstrap_servers: str = "localhost:19092",
    group_id: str = "urbanflow-live-aggregator",
    output_dir: Path = STREAMING_DIR,
    persist_interval_seconds: float = 5.0,
    max_messages: int = 0,
) -> None:
    try:
        from confluent_kafka import Consumer, KafkaError
    except ImportError as exc:
        raise RuntimeError("Install requirements-streaming.txt to run the Kafka consumer") from exc

    consumer = Consumer(
        {
            "bootstrap.servers": bootstrap_servers,
            "group.id": group_id,
            "auto.offset.reset": "latest",
            "enable.auto.commit": True,
        }
    )
    aggregator = MobilityAggregator(output_dir=output_dir)
    consumer.subscribe(TOPICS)
    aggregator.persist()
    processed = 0
    last_persisted = time.monotonic()
    LOGGER.info("Consuming topics %s from %s", TOPICS, bootstrap_servers)

    try:
        while max_messages <= 0 or processed < max_messages:
            message = consumer.poll(1.0)
            if message is None:
                if time.monotonic() - last_persisted >= persist_interval_seconds:
                    aggregator.persist()
                    last_persisted = time.monotonic()
                continue
            if message.error():
                if message.error().code() == KafkaError._PARTITION_EOF:
                    continue
                raise RuntimeError(f"Kafka consumer error: {message.error()}")

            try:
                event = json.loads(message.value().decode("utf-8"))
                aggregator.process_event(message.topic(), event)
                processed += 1
                LOGGER.info("Processed %s event %s", message.topic(), event.get("event_id"))
            except (json.JSONDecodeError, UnicodeDecodeError, KeyError, TypeError, ValueError) as exc:
                LOGGER.exception("Skipping malformed event from %s: %s", message.topic(), exc)

            if time.monotonic() - last_persisted >= persist_interval_seconds:
                aggregator.persist()
                last_persisted = time.monotonic()
    except KeyboardInterrupt:
        LOGGER.info("Consumer interrupted after %s messages", processed)
    finally:
        aggregator.persist()
        consumer.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Aggregate live UrbanFlow Kafka events into serving snapshots.")
    parser.add_argument("--bootstrap-servers", default="localhost:19092")
    parser.add_argument("--group-id", default="urbanflow-live-aggregator")
    parser.add_argument("--output-dir", type=Path, default=STREAMING_DIR)
    parser.add_argument("--persist-interval", type=float, default=5.0)
    parser.add_argument("--max-messages", type=int, default=0)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s")
    run_consumer(
        args.bootstrap_servers,
        args.group_id,
        args.output_dir,
        args.persist_interval,
        args.max_messages,
    )
