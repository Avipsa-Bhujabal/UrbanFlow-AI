# UrbanFlow AI Airflow Orchestration

Apache Airflow is an optional orchestration layer for scheduling, retrying, observing, and validating the existing UrbanFlow batch pipeline. It does not replace the local CLI: `python -m src.pipeline` remains the fastest way to run the project without Airflow.

## DAG

- DAG ID: `urbanflow_daily_pipeline`
- Schedule: daily (`@daily`)
- Catchup: disabled
- Maximum active runs: 1
- Retries: 2 per task
- Retry delay: 5 minutes
- Task execution timeout: 45 minutes

Task dependency chain:

```text
generate_or_validate_raw_data
  -> ingest_bronze
  -> transform_silver
  -> build_gold_tables
  -> build_geospatial_gold_tables
  -> train_demand_model
  -> export_powerbi_csvs
  -> validate_outputs
```

| Task | Responsibility |
| --- | --- |
| `generate_or_validate_raw_data` | Generates synthetic raw files or validates real taxi/weather/transit inputs and selects fallback mode |
| `ingest_bronze` | Normalizes source schemas and writes bronze parquet tables |
| `transform_silver` | Cleans, validates, standardizes, and enriches source records |
| `build_gold_tables` | Creates the trip feature table and core demand/congestion/KPI marts |
| `build_geospatial_gold_tables` | Creates H3 demand, heatmap, hotspot, and OD-flow marts plus optional Folium maps |
| `train_demand_model` | Compares the mean baseline and Random Forest and logs MLflow artifacts |
| `export_powerbi_csvs` | Exports all core and geospatial gold tables to `outputs/powerbi/` |
| `validate_outputs` | Fails the DAG when required tables, model artifacts, or CSV exports are missing or empty |

Each task logs its input mode, output paths, row counts, metrics, or validation result through the Airflow task logger.

## Files

```text
airflow/
  dags/
    urbanflow_pipeline_dag.py
  logs/
  Dockerfile
  README.md
docker-compose.airflow.yml
```

The Docker image is pinned to Apache Airflow `2.10.5` with Python 3.11. It installs the existing base requirements inside the Airflow image. Set `INSTALL_GIS=true` during the build to include native H3 and Folium support; otherwise the normal lightweight geospatial fallbacks remain active.

## Windows Prerequisites

- Docker Desktop using the WSL 2 backend
- Docker Compose v2 (`docker compose`)
- At least 4 GB of memory available to Docker Desktop
- The UrbanFlow repository available to Docker Desktop file sharing

Airflow is not supported as a native Windows service. The Docker workflow below is the recommended Windows path.

## Start Airflow on Windows

Open PowerShell in the repository root:

```powershell
Set-Location "D:\UrbanFlow AI"
$env:AIRFLOW_UID = "50000"
$env:URBANFLOW_DATA_MODE = "synthetic"
$env:URBANFLOW_H3_RESOLUTION = "8"
```

Build the optional Airflow image:

```powershell
docker compose -f docker-compose.airflow.yml build
```

Initialize the metadata database and admin user:

```powershell
docker compose -f docker-compose.airflow.yml up airflow-init
```

Start the webserver and scheduler:

```powershell
docker compose -f docker-compose.airflow.yml up -d airflow-webserver airflow-scheduler
```

Open `http://localhost:8080` and sign in with:

```text
Username: admin
Password: admin
```

Change these demo credentials before exposing Airflow outside a local development machine.

The DAG is paused when first created. In the Airflow UI, locate `urbanflow_daily_pipeline`, unpause it, and select **Trigger DAG**.

## Real Data Mode

Place source files in the documented raw folders, then set the mode before starting the services:

```powershell
$env:URBANFLOW_DATA_MODE = "real"
docker compose -f docker-compose.airflow.yml up -d airflow-webserver airflow-scheduler
```

If required real taxi or weather data is missing, the first task logs a warning and switches that DAG run to the synthetic fallback. Missing transit data remains optional.

## Optional Native GIS Support

Rebuild with GIS dependencies:

```powershell
$env:INSTALL_GIS = "true"
docker compose -f docker-compose.airflow.yml build --no-cache
docker compose -f docker-compose.airflow.yml up airflow-init
docker compose -f docker-compose.airflow.yml up -d airflow-webserver airflow-scheduler
```

Native GIS support enables H3 indexes and Folium HTML map exports. Without it, the DAG still creates geospatial gold tables using deterministic NYC grid cells.

## Airflow CLI Commands

List DAGs:

```powershell
docker compose -f docker-compose.airflow.yml exec airflow-scheduler airflow dags list
```

Inspect the task graph:

```powershell
docker compose -f docker-compose.airflow.yml exec airflow-scheduler airflow tasks list urbanflow_daily_pipeline --tree
```

Trigger a run:

```powershell
docker compose -f docker-compose.airflow.yml exec airflow-scheduler airflow dags trigger urbanflow_daily_pipeline
```

List recent DAG runs:

```powershell
docker compose -f docker-compose.airflow.yml exec airflow-scheduler airflow dags list-runs -d urbanflow_daily_pipeline
```

Follow scheduler logs:

```powershell
docker compose -f docker-compose.airflow.yml logs -f airflow-scheduler
```

Follow a task's logs through the Airflow UI by selecting the DAG run, selecting the task, and opening **Logs**.

## Stop Airflow

Stop containers while preserving the Postgres metadata volume:

```powershell
docker compose -f docker-compose.airflow.yml down
```

To fully reset local Airflow metadata, use `docker compose -f docker-compose.airflow.yml down -v`. This deletes the Airflow Postgres volume and should only be used when a clean reset is intended.

## Local Pipeline Remains Available

Airflow is not required for normal development or tests:

```powershell
python -m src.pipeline --data-mode synthetic --h3-resolution 8
pytest
```

Both execution paths call the same ingestion, transformation, feature, GIS, export, and training functions. This avoids separate business logic for scheduled and local runs.
