from __future__ import annotations

import logging
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path


PROJECT_ROOT = Path(
    os.getenv("URBANFLOW_PROJECT_DIR", Path(__file__).resolve().parents[2])
).resolve()
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from airflow.decorators import dag, task

from src.config import get_data_mode, get_h3_resolution
from src.features.build_features import (
    CORE_GOLD_TABLES,
    GEOSPATIAL_GOLD_TABLES,
    build_core_gold,
    build_geospatial_gold,
    export_powerbi_tables,
)
from src.ingestion.ingest import SUPPORTED_SUFFIXES, ingest_all
from src.ingestion.synthetic_data import generate_sample_data
from src.models.train import train_model
from src.transformation.clean import build_silver
from src.utils.io import read_table
from src.utils.paths import (
    BRONZE_DIR,
    FEATURE_IMPORTANCE_PATH,
    GOLD_DIR,
    METRICS_PATH,
    MODEL_PATH,
    POWERBI_DIR,
    RAW_DIR,
    RAW_TAXI_DIR,
    RAW_TRANSIT_DIR,
    RAW_WEATHER_DIR,
    SILVER_DIR,
    ensure_directories,
)


LOGGER = logging.getLogger("airflow.task.urbanflow")
DEFAULT_ARGS = {
    "owner": "urbanflow",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "execution_timeout": timedelta(minutes=45),
}


def _data_files(directory: Path) -> list[Path]:
    if not directory.exists():
        return []
    return sorted(
        path for path in directory.iterdir() if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES
    )


@dag(
    dag_id="urbanflow_daily_pipeline",
    description="Daily UrbanFlow bronze-to-serving mobility analytics pipeline",
    schedule="@daily",
    start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
    catchup=False,
    default_args=DEFAULT_ARGS,
    max_active_runs=1,
    tags=["urbanflow", "mobility", "batch", "analytics"],
)
def urbanflow_daily_pipeline():
    @task(task_id="generate_or_validate_raw_data")
    def generate_or_validate_raw_data() -> dict[str, object]:
        ensure_directories()
        requested_mode = get_data_mode()
        h3_resolution = get_h3_resolution()
        LOGGER.info("Preparing UrbanFlow raw data in %s mode", requested_mode)

        effective_mode = requested_mode
        if requested_mode == "synthetic":
            generated = generate_sample_data(RAW_DIR)
            LOGGER.info("Generated synthetic raw files: %s", generated)
        else:
            taxi_files = _data_files(RAW_TAXI_DIR)
            weather_files = _data_files(RAW_WEATHER_DIR)
            transit_files = _data_files(RAW_TRANSIT_DIR)
            if not taxi_files or not weather_files:
                LOGGER.warning(
                    "Required real files are missing (taxi=%s, weather=%s). "
                    "The Airflow run will use the synthetic fallback.",
                    len(taxi_files),
                    len(weather_files),
                )
                generate_sample_data(RAW_DIR)
                effective_mode = "synthetic"
            else:
                LOGGER.info(
                    "Validated real inputs: %s taxi, %s weather, %s optional transit files",
                    len(taxi_files),
                    len(weather_files),
                    len(transit_files),
                )
                if not transit_files:
                    LOGGER.warning("No transit files found; ingestion will use synthetic transit delays")

        return {"data_mode": effective_mode, "h3_resolution": h3_resolution}

    @task(task_id="ingest_bronze")
    def ingest_bronze(run_config: dict[str, object]) -> dict[str, str]:
        mode = str(run_config["data_mode"])
        LOGGER.info("Starting bronze ingestion with data_mode=%s", mode)
        targets = ingest_all(data_mode=mode)
        result = {name: str(path) for name, path in targets.items()}
        LOGGER.info("Bronze ingestion completed: %s", result)
        return result

    @task(task_id="transform_silver")
    def transform_silver(_bronze_outputs: dict[str, str]) -> dict[str, int]:
        LOGGER.info("Starting silver cleaning and validation")
        tables = build_silver()
        counts = {name: len(frame) for name, frame in tables.items()}
        LOGGER.info("Silver transformation completed with row counts: %s", counts)
        return counts

    @task(task_id="build_gold_tables")
    def build_gold_tables_task(
        _silver_counts: dict[str, int], run_config: dict[str, object]
    ) -> dict[str, int]:
        resolution = int(run_config["h3_resolution"])
        LOGGER.info("Building core gold tables with H3 resolution %s", resolution)
        tables = build_core_gold(h3_resolution=resolution)
        counts = {name: len(frame) for name, frame in tables.items()}
        LOGGER.info("Core gold tables completed: %s", counts)
        return counts

    @task(task_id="build_geospatial_gold_tables")
    def build_geospatial_gold_tables_task(
        _gold_counts: dict[str, int], run_config: dict[str, object]
    ) -> dict[str, int]:
        resolution = int(run_config["h3_resolution"])
        LOGGER.info("Building geospatial gold tables with H3 resolution %s", resolution)
        tables = build_geospatial_gold(h3_resolution=resolution)
        counts = {name: len(frame) for name, frame in tables.items()}
        LOGGER.info("Geospatial gold tables completed: %s", counts)
        return counts

    @task(task_id="train_demand_model")
    def train_demand_model(_geospatial_counts: dict[str, int]) -> dict[str, object]:
        LOGGER.info("Training baseline and Random Forest demand models")
        metrics = train_model()
        LOGGER.info("Demand model training completed: %s", metrics)
        return metrics

    @task(task_id="export_powerbi_csvs")
    def export_powerbi_csvs(_model_metrics: dict[str, object]) -> dict[str, str]:
        LOGGER.info("Exporting core and geospatial gold tables for Power BI")
        exports = export_powerbi_tables()
        LOGGER.info("Power BI exports completed: %s", exports)
        return exports

    @task(task_id="validate_outputs")
    def validate_outputs(exports: dict[str, str]) -> dict[str, object]:
        LOGGER.info("Validating UrbanFlow pipeline outputs")
        required_table_dirs = {
            *(BRONZE_DIR / name for name in ["taxi_trips", "weather", "transit_delays"]),
            *(SILVER_DIR / name for name in ["taxi_trips", "weather", "transit_delays"]),
            *(GOLD_DIR / name for name in [*CORE_GOLD_TABLES, *GEOSPATIAL_GOLD_TABLES]),
        }
        missing = [str(path) for path in required_table_dirs if not path.exists()]

        required_artifacts = [MODEL_PATH, METRICS_PATH, FEATURE_IMPORTANCE_PATH]
        missing.extend(str(path) for path in required_artifacts if not path.exists() or path.stat().st_size == 0)

        expected_exports = [POWERBI_DIR / f"{name}.csv" for name in [*CORE_GOLD_TABLES, *GEOSPATIAL_GOLD_TABLES]]
        missing.extend(str(path) for path in expected_exports if not path.exists() or path.stat().st_size == 0)

        if missing:
            raise FileNotFoundError(f"UrbanFlow output validation failed. Missing or empty: {missing}")

        row_counts = {
            name: len(read_table(GOLD_DIR / name)) for name in [*CORE_GOLD_TABLES, *GEOSPATIAL_GOLD_TABLES]
        }
        empty_tables = [name for name, count in row_counts.items() if count == 0]
        if empty_tables:
            raise ValueError(f"UrbanFlow output validation found empty gold tables: {empty_tables}")

        LOGGER.info("Output validation succeeded with gold row counts: %s", row_counts)
        return {
            "status": "success",
            "validated_exports": len(exports),
            "gold_row_counts": row_counts,
        }

    run_config = generate_or_validate_raw_data()
    bronze_outputs = ingest_bronze(run_config)
    silver_counts = transform_silver(bronze_outputs)
    gold_counts = build_gold_tables_task(silver_counts, run_config)
    geospatial_counts = build_geospatial_gold_tables_task(gold_counts, run_config)
    model_metrics = train_demand_model(geospatial_counts)
    exports = export_powerbi_csvs(model_metrics)
    validate_outputs(exports)


dag = urbanflow_daily_pipeline()
