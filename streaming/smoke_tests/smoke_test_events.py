from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from streaming.consumers.mobility_event_consumer import MobilityAggregator
from streaming.producers.taxi_event_producer import create_taxi_event
from streaming.producers.transit_delay_producer import create_transit_delay_event
from streaming.producers.weather_event_producer import create_weather_event


def main() -> None:
    rng = np.random.default_rng(42)
    with tempfile.TemporaryDirectory(prefix="urbanflow-streaming-") as temporary:
        output_dir = Path(temporary)
        aggregator = MobilityAggregator(output_dir=output_dir, h3_resolution=8)

        for _ in range(20):
            aggregator.process_event("taxi_trips_live", create_taxi_event(rng))
        for _ in range(5):
            aggregator.process_event("weather_events_live", create_weather_event(rng))
        for _ in range(5):
            aggregator.process_event("transit_delays_live", create_transit_delay_event(rng))

        paths = aggregator.persist()
        assert all(path.exists() and path.stat().st_size > 0 for path in paths.values())
        assert int(pd.read_csv(paths["demand"])["demand"].sum()) == 20
        assert int(pd.read_csv(paths["h3_demand"])["demand"].sum()) == 20
        assert not pd.read_csv(paths["congestion"]).empty
        print("Streaming event/aggregation smoke test passed")
        for name, path in paths.items():
            print(f"  {name}: {path}")


if __name__ == "__main__":
    main()
