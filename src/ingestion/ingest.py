from __future__ import annotations

from pathlib import Path

from src.ingestion.synthetic_data import generate_sample_data
from src.utils.io import read_table, write_delta_style
from src.utils.paths import BRONZE_DIR, RAW_DIR, ensure_directories


def _default_or_generate(raw_dir: Path, name: str, sample_key: str) -> Path:
    candidates = list(raw_dir.glob(f"*{name}*.csv")) + list(raw_dir.glob(f"*{name}*.parquet"))
    if candidates:
        return candidates[0]
    generated = generate_sample_data(raw_dir)
    return generated[sample_key]


def ingest_all(raw_dir: Path = RAW_DIR, bronze_dir: Path = BRONZE_DIR) -> dict[str, Path]:
    ensure_directories()
    sources = {
        "taxi_trips": _default_or_generate(raw_dir, "taxi", "taxi"),
        "weather": _default_or_generate(raw_dir, "weather", "weather"),
        "transit_delays": _default_or_generate(raw_dir, "delay", "delays"),
    }
    targets = {}
    for table, source in sources.items():
        df = read_table(source)
        df["source_file"] = str(source.name)
        targets[table] = write_delta_style(df, bronze_dir / table)
    return targets


if __name__ == "__main__":
    for table, path in ingest_all().items():
        print(f"{table}: {path}")
