from __future__ import annotations

import warnings
from collections.abc import Callable
from pathlib import Path

import pandas as pd

from src.config import DataMode, get_data_mode
from src.ingestion.normalize import normalize_taxi_data, normalize_transit_data, normalize_weather_data
from src.ingestion.synthetic_data import generate_sample_data
from src.utils.io import read_table, write_delta_style
from src.utils.paths import (
    BRONZE_DIR,
    RAW_DIR,
    RAW_TAXI_DIR,
    RAW_TRANSIT_DIR,
    RAW_WEATHER_DIR,
    ensure_directories,
)


Normalizer = Callable[[pd.DataFrame], pd.DataFrame]
SUPPORTED_SUFFIXES = {".csv", ".parquet"}


def _source_files(directory: Path) -> list[Path]:
    if not directory.exists():
        return []
    return sorted(
        path for path in directory.iterdir() if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES
    )


def _read_and_normalize(files: list[Path], normalizer: Normalizer) -> pd.DataFrame:
    frames = []
    for path in files:
        frame = read_table(path)
        frame["_source_file"] = path.name
        frames.append(frame)
    raw = pd.concat(frames, ignore_index=True)
    normalized = normalizer(raw)
    normalized["source_file"] = raw["_source_file"].to_numpy()
    return normalized


def _synthetic_tables(raw_dir: Path) -> dict[str, pd.DataFrame]:
    paths = generate_sample_data(raw_dir)
    return {
        "taxi_trips": _read_and_normalize([paths["taxi"]], normalize_taxi_data),
        "weather": _read_and_normalize([paths["weather"]], normalize_weather_data),
        "transit_delays": _read_and_normalize([paths["delays"]], normalize_transit_data),
    }


def _real_tables(raw_dir: Path) -> dict[str, pd.DataFrame]:
    taxi_dir = raw_dir / RAW_TAXI_DIR.name
    weather_dir = raw_dir / RAW_WEATHER_DIR.name
    transit_dir = raw_dir / RAW_TRANSIT_DIR.name
    taxi_files = _source_files(taxi_dir)
    weather_files = _source_files(weather_dir)

    missing = []
    if not taxi_files:
        missing.append(str(taxi_dir))
    if not weather_files:
        missing.append(str(weather_dir))
    if missing:
        warnings.warn(
            "Real data_mode requested, but required input files were not found in "
            f"{', '.join(missing)}. Falling back to synthetic data.",
            RuntimeWarning,
            stacklevel=2,
        )
        return _synthetic_tables(raw_dir)

    transit_files = _source_files(transit_dir)
    if transit_files:
        transit = _read_and_normalize(transit_files, normalize_transit_data)
    else:
        warnings.warn(
            f"No optional transit files found in {transit_dir}. Using synthetic transit delays.",
            RuntimeWarning,
            stacklevel=2,
        )
        synthetic_paths = generate_sample_data(raw_dir)
        transit = _read_and_normalize([synthetic_paths["delays"]], normalize_transit_data)

    return {
        "taxi_trips": _read_and_normalize(taxi_files, normalize_taxi_data),
        "weather": _read_and_normalize(weather_files, normalize_weather_data),
        "transit_delays": transit,
    }


def ingest_all(
    raw_dir: Path = RAW_DIR,
    bronze_dir: Path = BRONZE_DIR,
    data_mode: str | DataMode | None = None,
) -> dict[str, Path]:
    ensure_directories()
    mode = get_data_mode(data_mode)
    tables = _real_tables(raw_dir) if mode == "real" else _synthetic_tables(raw_dir)

    targets = {}
    for table, frame in tables.items():
        targets[table] = write_delta_style(frame, bronze_dir / table)
    return targets


if __name__ == "__main__":
    for table, path in ingest_all().items():
        print(f"{table}: {path}")
