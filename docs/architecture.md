# UrbanFlow AI Architecture

UrbanFlow AI is a local-first, production-inspired mobility analytics platform. It separates ingestion, data quality, feature engineering, geospatial aggregation, model training, serving, and visualization into explicit stages so each part can be tested and replaced independently.

## System Architecture

```mermaid
flowchart LR
    subgraph Sources[Batch Data Sources]
        TLC[NYC TLC taxi<br/>CSV / Parquet]
        NOAA[NOAA weather<br/>CSV / Parquet]
        MTA[MTA / transit delays<br/>optional CSV / Parquet]
    end

    MODE{data_mode<br/>real or synthetic}
    SYN[Synthetic generator<br/>fallback dataset]
    RAW[(Raw files<br/>data/raw)]

    TLC --> MODE
    NOAA --> MODE
    MTA --> MODE
    MODE -->|real files available| RAW
    MODE -->|synthetic mode or missing files| SYN
    SYN --> RAW

    AIRFLOW[Optional Airflow DAG<br/>schedule, retries, logs, validation]
    AIRFLOW -. orchestrates .-> RAW
    AIRFLOW -. orchestrates .-> BRONZE
    AIRFLOW -. orchestrates .-> SILVER
    AIRFLOW -. orchestrates .-> GOLD

    subgraph Medallion[Medallion Data Pipeline]
        BRONZE[(Bronze<br/>normalized source records)]
        SILVER[(Silver<br/>cleaned and validated data)]
        FEATURES[Feature engineering<br/>time, weather, demand, congestion]
        GOLD[(Gold analytics marts<br/>zone, hourly, KPI tables)]
    end

    RAW --> BRONZE --> SILVER --> FEATURES --> GOLD

    subgraph GIS[Optional GIS Layer]
        COORDS[Coordinates and<br/>NYC zone centroids]
        H3[H3 indexes<br/>configurable resolution]
        GEOGOLD[(Geospatial gold marts<br/>heatmaps, hotspots, OD flows)]
        MAPS[Folium HTML maps]
    end

    SILVER --> COORDS --> H3
    FEATURES --> H3 --> GEOGOLD --> MAPS

    subgraph ML[Model Training and Tracking]
        TRAIN[Baseline and<br/>Random Forest training]
        MLFLOW[MLflow experiments<br/>MAE, RMSE, R2]
        MODEL[(Serialized model<br/>feature importance)]
    end

    GOLD --> TRAIN
    TRAIN --> MLFLOW
    TRAIN --> MODEL

    subgraph Serving[Serving and Analytics]
        API[FastAPI<br/>analytics and inference]
        STREAMLIT[Streamlit<br/>operations and GIS UI]
        CSV[Power BI-ready<br/>CSV exports]
        POWERBI[Power BI<br/>three-page dashboard]
    end

    GOLD --> API
    GEOGOLD --> API
    MODEL --> API
    API --> STREAMLIT
    MAPS --> STREAMLIT
    GOLD --> CSV
    GEOGOLD --> CSV
    CSV --> POWERBI

    subgraph Streaming[Optional Real-Time Layer]
        PRODUCERS[Taxi, weather, and<br/>transit event producers]
        KAFKA[Kafka / Redpanda<br/>three live topics]
        CONSUMER[Mobility event consumer<br/>stateful aggregation]
        LIVE[(Live CSV/JSON snapshots<br/>demand, congestion, H3, events)]
    end

    PRODUCERS --> KAFKA --> CONSUMER --> LIVE
    LIVE --> API
    LIVE --> STREAMLIT

    subgraph Copilot[Optional UrbanFlow Copilot]
        RULES[Local rule-based<br/>gold-table analysis]
        PROVIDER[OpenAI or Gemini<br/>only when key exists]
    end

    CSV --> RULES
    RULES --> API
    RULES --> STREAMLIT
    RULES -. grounded context .-> PROVIDER
    PROVIDER -. refined answer .-> RULES
```

## Component Responsibilities

### Batch sources and fallback

- **NYC TLC taxi data** supplies trip timestamps, pickup/dropoff zones, fares, distances, and optional coordinates.
- **NOAA weather data** supplies hourly or daily weather conditions, temperature, precipitation, and wind.
- **Transit delay data** is optional and contributes route, zone, delay, and incident signals.
- `URBANFLOW_DATA_MODE` or `--data-mode` selects `real` or `synthetic` ingestion.
- If required real taxi or weather files are unavailable, ingestion emits a warning and uses a coherent synthetic dataset rather than leaving downstream layers partially populated.

### Bronze layer

The bronze layer preserves normalized source records in table-specific parquet folders. Column aliases from TLC, NOAA, and transit exports are mapped into stable UrbanFlow schemas while source filenames remain available for lineage.

### Silver layer

The silver layer applies data quality rules and type normalization:

- Parses and floors timestamps.
- Standardizes zone and weather labels.
- Removes invalid trip durations, distances, and fares.
- Fills supported missing values.
- Adds realistic NYC coordinates when source coordinates are missing.
- Retains route, delay, weather, and source-lineage fields.

### Gold and feature layers

Feature engineering joins taxi, weather, and transit records and creates pickup hour, weekday, weekend, rush-hour, demand, duration, and congestion signals. Gold marts aggregate these features for APIs, dashboards, Power BI, and model training.

Core gold outputs include:

- Hourly demand by zone.
- Demand and congestion by zone.
- Operational KPIs.
- Trip-level feature data.
- Ranked congestion zones.

### GIS layer

The GIS layer enriches trips with pickup/dropoff latitude and longitude. Known synthetic zones use realistic centroids; unknown TLC zones receive deterministic coordinates inside NYC bounds when a formal zone lookup is unavailable.

With the optional `h3` package installed, trips receive native `pickup_h3` and `dropoff_h3` indexes. Without it, a deterministic grid identifier keeps the base pipeline and geospatial marts operational. Geospatial gold tables cover H3 demand, zone heatmaps, congestion hotspots, and origin-destination flows. Folium map export is also optional.

### Model training and MLflow

The machine learning stage trains a mean-prediction baseline and a Random Forest on the same split. Nested MLflow runs capture MAE, RMSE, and R2 for both models, while the parent run records comparison metrics. The Random Forest pipeline and encoded feature importance are persisted as artifacts for inference and review.

### Serving and consumption

- **FastAPI** reads gold tables and the serialized model to provide health, demand, congestion, geospatial, and prediction endpoints.
- **Streamlit** provides operational KPIs, demand/congestion analysis, prediction controls, and a geospatial page.
- **Power BI exports** provide stable CSV contracts for executive, zone, congestion, forecasting, and model-insight reporting.
- **Folium exports** provide portable HTML maps that can be embedded in Streamlit or opened independently.

### Optional real-time layer

Redpanda provides a Kafka-compatible local broker for `taxi_trips_live`, `weather_events_live`, and `transit_delays_live`. Independent producers emit realistic events while one consumer maintains in-memory demand, congestion, and H3 aggregates. Atomic CSV/JSON snapshots decouple Kafka consumption from FastAPI and Streamlit reads. The entire layer is optional: no Kafka package is imported by the batch pipeline.

### Optional Copilot layer

UrbanFlow Copilot reads only local Power BI-ready gold CSVs and computes deterministic answers for demand, congestion trends, weather-duration comparisons, and H3 hotspots. If an OpenAI or Gemini key is present, the question and grounded aggregate analysis can be sent for concise language refinement. Missing keys, network failures, or provider errors leave the local answer fully functional. Keys are read from environment variables and never stored in source code.

## End-to-End Data Flow

1. The pipeline resolves `data_mode` and checks the expected raw subdirectories.
2. Real CSV/parquet files are loaded and schema-normalized, or synthetic data is generated as the selected mode/fallback.
3. Normalized records are written to bronze taxi, weather, and transit tables.
4. Silver transformations clean records, enforce bounds, standardize timestamps, and fill coordinates.
5. Feature engineering joins hourly weather and zone delays to taxi trips.
6. Temporal, demand, congestion, coordinate, and H3 features are calculated.
7. Core and geospatial gold tables are written to parquet-style table folders and Power BI-ready CSVs.
8. Model training compares the baseline and Random Forest, logs experiments to MLflow, and saves model artifacts.
9. FastAPI serves gold analytics and demand inference from local artifacts.
10. Streamlit, Folium, and Power BI consume the serving layer or exported gold datasets.

## Configuration and Runtime Boundaries

| Setting | Default | Purpose |
| --- | --- | --- |
| `URBANFLOW_BASE_DIR` | Repository root | Overrides data and output root paths |
| `URBANFLOW_DATA_MODE` | `synthetic` | Selects real or synthetic ingestion |
| `URBANFLOW_H3_RESOLUTION` | `8` | Controls H3 spatial granularity |
| `URBANFLOW_API_URL` | `http://localhost:8000` | Connects Streamlit to FastAPI |

Base dependencies support ingestion, transformation, ML, API, and Streamlit workflows. Spark/Delta and GIS dependencies are separated into `requirements-spark.txt` and `requirements-gis.txt`, keeping optional capabilities from blocking a lightweight local run.

## Why This Architecture Is Production-Inspired

The project is intentionally laptop-friendly, but its boundaries mirror common production data platforms:

- **Medallion layers** separate immutable-ish source ingestion, data-quality transformations, and consumption-ready marts.
- **Stable schemas and lineage** isolate changing external datasets from downstream consumers.
- **Configuration-driven modes** support development fixtures and real inputs without separate codebases.
- **Graceful optional dependencies** let GIS and Spark capabilities scale independently.
- **Feature and model separation** prevents serving code from retraining models during normal requests.
- **Baseline comparison and experiment tracking** make model quality measurable rather than assumed.
- **Multiple serving contracts** support REST clients, operational dashboards, maps, and BI tools from shared gold data.
- **Containerization and tests** provide repeatable execution and regression protection.
- **Optional Airflow orchestration** adds scheduling, retries, observability, dependency management, and output validation without duplicating pipeline business logic.
- **Optional Kafka-compatible streaming** demonstrates event contracts, topic isolation, consumer aggregation, and real-time serving while keeping batch workloads independent.
- **Grounded optional AI** separates deterministic analytics from provider-generated language, preserving reproducibility and a no-key execution path.

A production deployment would replace local folders with object storage and managed Delta tables, schedule the pipeline with an orchestrator, use a model registry, add authentication and observability, and deploy API/dashboard containers behind managed infrastructure. The current architecture keeps those migration paths clear without requiring cloud services for the first runnable version.
