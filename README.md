# UrbanFlow AI

UrbanFlow AI is an end-to-end city mobility analytics platform built around NYC-style taxi trips, weather, and transit delay signals. It demonstrates a practical data engineering workflow from raw ingestion through bronze, silver, and gold layers, then serves analytics through FastAPI, Streamlit, MLflow, and Power BI-ready CSV exports.

## Architecture

```text
CSV / parquet inputs
        |
        v
data/raw -> data/bronze -> data/silver -> data/gold
                              |
                              v
                   features + gold marts
                              |
             +----------------+----------------+
             v                                 v
      scikit-learn + MLflow              FastAPI / Streamlit
             |
             v
      outputs/powerbi/*.csv
```

## What It Includes

- Ingestion for taxi, weather, and transit-style delay CSV/parquet data.
- Synthetic sample data generation when real datasets are not present.
- Delta Lake-style folder layout for bronze, silver, and gold tables.
- Cleaning for timestamps, zones, missing values, fares, distances, and trip duration.
- Feature engineering for pickup hour, weekday/weekend, rush hour, weather condition, demand by zone, average trip duration, and congestion score.
- Demand prediction model using scikit-learn Random Forest.
- MLflow experiment tracking under `mlruns/`.
- FastAPI endpoints for health, zone demand, demand prediction, and congestion rankings.
- Streamlit dashboard with KPIs, demand charts, congestion trends, and a prediction form.
- CSV exports in `outputs/powerbi/` for Power BI import.
- Docker Compose services for the API and dashboard.

## Project Structure

```text
urbanflow-ai/
  data/
    raw/
    bronze/
    silver/
    gold/
  notebooks/
  src/
    ingestion/
    transformation/
    features/
    models/
    api/
    dashboard/
    utils/
  tests/
  outputs/
  README.md
  requirements.txt
  docker-compose.yml
```

## Local Setup

```bash
cd urbanflow-ai
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Optional Spark/Delta dependencies are split out because PySpark is large:

```bash
pip install -r requirements-spark.txt
```

Run the full pipeline:

```bash
python -m src.pipeline
```

If `data/raw/` does not contain taxi, weather, or delay files, the pipeline creates synthetic data automatically.

Start the API:

```bash
uvicorn src.api.main:app --reload --port 8000
```

Start the dashboard:

```bash
streamlit run src/dashboard/app.py
```

Run tests:

```bash
pytest
```

## Docker

```bash
docker compose up --build
```

To build the image with PySpark and Delta Lake installed:

```bash
docker compose build --build-arg INSTALL_SPARK=true
docker compose up
```

Services:

- API: `http://localhost:8000`
- API docs: `http://localhost:8000/docs`
- Dashboard: `http://localhost:8501`

## API Endpoints

- `GET /health`
- `GET /zones/demand?limit=25`
- `POST /predict/demand`
- `GET /congestion/top-zones?limit=10`

Example prediction payload:

```json
{
  "pickup_zone": "Midtown",
  "pickup_hour": 8,
  "day_of_week": 1,
  "is_weekend": 0,
  "rush_hour_flag": 1,
  "weather_condition": "rain",
  "temperature_f": 48.0,
  "precipitation_in": 0.1,
  "avg_trip_duration": 22.5,
  "congestion_score": 14.2
}
```

## Power BI Exports

After `python -m src.pipeline`, CSV files are written to:

```text
outputs/powerbi/
  congestion_top_zones.csv
  demand_by_zone.csv
  demand_hourly.csv
  feature_table.csv
  kpis.csv
```

Import these files into Power BI Desktop and relate them by `pickup_zone` and `pickup_hour_ts`.

## Screenshots

Add screenshots here after running the dashboard:

- `outputs/screenshots/dashboard-kpis.png`
- `outputs/screenshots/demand-by-zone.png`
- `outputs/screenshots/congestion-trends.png`
- `outputs/screenshots/prediction-form.png`

## Resume Bullet Points

- Built an end-to-end urban mobility analytics platform using Python, PySpark-ready Delta Lake-style layers, FastAPI, Streamlit, scikit-learn, MLflow, and Docker.
- Designed bronze, silver, and gold data pipelines for NYC-style taxi trips, weather, and transit delay data with data quality cleaning and feature engineering.
- Developed a demand prediction model with experiment tracking and exposed model inference through a production-style FastAPI endpoint.
- Created Power BI-ready gold exports and an interactive Streamlit dashboard for demand, congestion, and operational KPIs.

## Notes

The first version is intentionally local-first. It uses pandas for reliable laptop execution while keeping the folder conventions and Spark utility needed to extend the project to PySpark and Delta Lake on larger data.
