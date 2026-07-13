# 🚕 UrbanFlow AI

UrbanFlow AI is an end-to-end city mobility analytics platform built around NYC-style taxi trips, weather, and transit delay signals. It demonstrates a practical data engineering workflow from raw ingestion through bronze, silver, and gold layers, then serves analytics through FastAPI, Streamlit, MLflow, and Power BI-ready CSV exports.

**Status:** ✅ GIS dependencies installed • ✅ Pipeline executed • ✅ Maps generated • ✅ Ready to deploy

## Quick Links

- 🚀 **Get Started**: See [Quick Start](#quick-start-with-gis-maps) below
- 📊 **View the Architecture**: [Architecture Documentation](docs/architecture.md)
- 🗺️ **See Generated Maps**: [Geospatial Visualizations](#generated-geospatial-visualizations)
- 📈 **Start the Dashboard**: `streamlit run src/dashboard/app.py`
- 🔌 **Run the API**: `uvicorn src.api.main:app --reload --port 8000`
- 📐 **Monitor Models**: `mlflow ui --backend-store-uri ./mlruns`

## Architecture

```text
NYC TLC + NOAA + optional transit files
                    |
             [data_mode selector] <--- synthetic fallback
                    |
                  raw
                    |
          bronze -> silver -> features
                              /      \
                         core gold   GIS/H3 gold
                            |          |
              +-------------+----------+-------------+
              |             |          |             |
        MLflow training  FastAPI   Folium maps   Power BI CSVs
              |             |
        saved RF model -----+-----> Streamlit
```

See [Architecture Documentation](docs/architecture.md) for the Mermaid system diagram, component responsibilities, end-to-end data flow, and production design rationale.

## What It Includes

- Mode-aware ingestion for real or synthetic taxi, weather, and transit-style delay data.
- Synthetic fallback with clear warnings when requested real datasets are unavailable.
- Delta Lake-style folder layout for bronze, silver, and gold tables.
- Cleaning for timestamps, zones, missing values, fares, distances, and trip duration.
- Feature engineering for pickup hour, weekday/weekend, rush hour, weather condition, demand by zone, average trip duration, and congestion score.
- Optional H3, GeoPandas, Shapely, Folium, and PyDeck support with lightweight coordinate/grid fallbacks.
- H3 demand, zone heatmap, congestion hotspot, and origin-destination flow marts.
- Demand prediction model using scikit-learn Random Forest.
- MLflow experiment tracking under `mlruns/`.
- FastAPI endpoints for health, zone demand, demand prediction, and congestion rankings.
- Streamlit dashboard with KPIs, demand charts, congestion trends, and a prediction form.
- CSV exports in `outputs/powerbi/` for Power BI import.
- Docker Compose services for the API and dashboard.
- Optional Redpanda/Kafka live-event simulation with producers, aggregation snapshots, APIs, and a Streamlit page.
- UrbanFlow Copilot for grounded gold-table questions with local rules and optional OpenAI/Gemini refinement.

## Project Structure

```text
urbanflow-ai/
  data/
    raw/
      taxi/
      weather/
      transit/
    bronze/
    silver/
    gold/
  notebooks/
  streaming/
    producers/
    consumers/
    smoke_tests/
  src/
    ingestion/
    transformation/
    features/
      geospatial.py
    models/
    api/
    dashboard/
      pages/
    copilot/
    utils/
  tests/
  outputs/
  README.md
  .env.example
  requirements.txt
  docker-compose.yml
```

## Local Setup

### Quick Start (with GIS Maps)

Get the pipeline running with all optional GIS dependencies and generate beautiful interactive maps in under 5 minutes:

```bash
# 1. Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 2. Install core and GIS dependencies
pip install -r requirements.txt -r requirements-gis.txt

# 3. Run the pipeline to generate data, models, and maps
python -m src.pipeline --data-mode synthetic --h3-resolution 8

# 4. View interactive maps
# - outputs/maps/demand_heatmap.html
# - outputs/maps/congestion_hotspots.html
# - outputs/maps/od_flows.html

# 5. Start the Streamlit dashboard
streamlit run src/dashboard/app.py
# Open http://localhost:8501 → Geospatial Analytics page
```

The pipeline execution creates:
- ✅ **Data Pipeline**: Bronze → Silver → Gold marts
- ✅ **ML Model**: Demand forecasting with MLflow tracking
- ✅ **Interactive Maps**: Folium visualizations in HTML
- ✅ **CSV Exports**: Power BI-ready geospatial tables
- ✅ **API Endpoints**: FastAPI with model inference

### Detailed Setup

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Optional Spark/Delta dependencies are split out because PySpark is large:

```bash
pip install -r requirements-spark.txt
```

**Optional GIS dependencies** (required for interactive maps):

```bash
pip install -r requirements-gis.txt
```

Optional Kafka/Redpanda client dependencies are also isolated:

```bash
pip install -r requirements-streaming.txt
```

Run the full pipeline with synthetic data (the default):

```bash
python -m src.pipeline --data-mode synthetic
```

Configure H3 resolution with a CLI argument or environment variable (default `8`):

```bash
python -m src.pipeline --data-mode synthetic --h3-resolution 8
```

```powershell
$env:URBANFLOW_H3_RESOLUTION = "8"
python -m src.pipeline
```

Without the optional `h3` package, the pipeline emits a warning and uses deterministic NYC grid cells so all base analytics continue to run. Installing `requirements-gis.txt` enables native H3 indexes and Folium map exports.

The mode can also be set with `URBANFLOW_DATA_MODE=synthetic` or `URBANFLOW_DATA_MODE=real`.

## Real Data Ingestion

Official dataset sources:

- [NYC TLC Trip Record Data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page)
- [NOAA Climate Data Online](https://www.ncei.noaa.gov/cdo-web/)
- [New York State MTA Open Data](https://data.ny.gov/browse?Dataset-Information_Agency=Metropolitan+Transportation+Authority)

Place downloaded files in these locations:

```text
data/raw/taxi/       NYC TLC CSV or parquet files
data/raw/weather/    NOAA-style CSV or parquet files
data/raw/transit/    Optional MTA/transit delay CSV or parquet files
```

Multiple files in each directory are combined. Files with other extensions are ignored.

Run the real-data path:

```bash
python -m src.pipeline --data-mode real
```

PowerShell environment configuration:

```powershell
$env:URBANFLOW_DATA_MODE = "real"
python -m src.pipeline
```

If taxi or weather files are missing, the pipeline emits a clear `RuntimeWarning` and runs the coherent synthetic dataset instead. Transit data is optional; when it is absent, the pipeline warns and supplies synthetic transit delays so existing congestion features remain available.

### Expected Columns

NYC TLC taxi normalization accepts common yellow/green taxi names:

- Pickup: `tpep_pickup_datetime`, `lpep_pickup_datetime`, or `pickup_datetime`
- Dropoff: `tpep_dropoff_datetime`, `lpep_dropoff_datetime`, or `dropoff_datetime`
- Zones: `PULocationID` and `DOLocationID`, or `pickup_zone` and `dropoff_zone`
- Measures: `passenger_count`, `trip_distance`, and `fare_amount` or `total_amount`

Taxi records are normalized to `trip_id`, pickup/dropoff timestamps and zones, passenger count, distance, and fare.

NOAA-style weather files accept `DATE`, `NAME`/`STATION`, `TAVG`/`TMP`, `PRCP`, and `AWND`, plus equivalent descriptive names. Output contains:

```text
date, hour, location, weather_condition, temp, precipitation, wind
```

Compatibility fields `timestamp`, `temperature_f`, and `precipitation_in` remain available to the existing feature pipeline. NOAA `TMP` encoded values are interpreted as tenths of degrees Celsius and converted to Fahrenheit; other temperature columns should use Fahrenheit.

Transit files accept aliases such as `route_id`, `station`, `delay`, and `event_time`. Output contains:

```text
route, zone, delay_minutes, timestamp
```

An optional `incident_count` is retained when available.

## GIS Analytics

Taxi records carry pickup/dropoff latitude and longitude. Synthetic trips use realistic jitter around NYC zone centroids. Real TLC rows use supplied coordinates when available; otherwise known zone centroids or deterministic NYC-bounded centroids are assigned.

The feature layer adds `pickup_h3` and `dropoff_h3`. The default H3 resolution is `8`, configurable from `0` through `15`.

Geospatial gold exports are written to `outputs/powerbi/`:

```text
gold_h3_demand.csv
gold_zone_heatmap.csv
gold_congestion_hotspots.csv
gold_od_flows.csv
```

With Folium installed, the pipeline also writes:

```text
outputs/maps/demand_heatmap.html
outputs/maps/congestion_hotspots.html
outputs/maps/od_flows.html
```

The Streamlit multipage application includes a **Geospatial Analytics** page with demand and congestion maps, top H3 cells, and OD route flows.

### Generated Geospatial Visualizations

The following interactive maps are generated when you run the pipeline with GIS dependencies installed:

#### Demand Heatmap by H3 Cells
![Demand Heatmap](docs/screenshots/gis-demand-heatmap.png)
*Interactive heatmap showing taxi demand distribution across H3 hexagonal cells across NYC, with darker red indicating higher demand concentration in Manhattan and Downtown Brooklyn.*

#### Congestion Hotspots
![Congestion Hotspots](docs/screenshots/gis-congestion-hotspots.png)
*Map highlighting zones experiencing the highest congestion scores based on trip duration and zone-level patterns, with cluster markers showing severity and frequency.*

#### Origin-Destination Flows
![OD Flows](docs/screenshots/gis-od-flows.png)
*Flow visualization mapping major taxi trip patterns across the city, showing directional arcs and volume between pickup and dropoff zones.*

## Model Evaluation

Training evaluates a mean-prediction baseline and the Random Forest on the same deterministic train/test split. Each model logs MAE, RMSE, and R2 in a nested MLflow run; the parent run records side-by-side comparison metrics.

The latest synthetic-data evaluation used 1,560 training rows and 521 test rows:

| Model | MAE | RMSE | R2 |
| --- | ---: | ---: | ---: |
| Mean baseline | 0.3385 | 0.4872 | -0.0003 |
| Random Forest | 0.3486 | 0.4961 | -0.0373 |

The mean baseline was better by `0.0101` MAE and `0.0089` RMSE. This is an important evaluation result rather than a hidden failure: the current synthetic hourly demand target has limited variance, so the Random Forest does not yet add predictive value. The Random Forest remains the serialized inference model to preserve the existing API and dashboard contract while richer real data is introduced.

Training outputs:

```text
outputs/demand_model.joblib
outputs/model_metrics.json
outputs/model/feature_importance.csv
mlruns/
```

Feature importance includes transformed feature names, their source feature, rank, and normalized importance. Inspect experiment runs locally with:

```bash
mlflow ui --backend-store-uri ./mlruns
```

### Model Limitations

- Current reported metrics are based on synthetic data and do not represent real NYC demand performance.
- Hourly zone demand is sparse and concentrated around small counts, making a mean predictor difficult to beat.
- The current random split is useful for a first comparison but does not simulate future forecasting; production evaluation should use time-based backtesting.
- Average trip duration and congestion can be contemporaneous signals. Forecasting use cases must ensure these values are available at prediction time to avoid leakage.
- The Random Forest is not yet tuned with cross-validation and does not provide calibrated uncertainty intervals.
- Production deployment would need drift monitoring, scheduled retraining, data-quality alerts, and performance slices by zone, weather, and time period.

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

To include optional GIS packages in Docker:

```bash
docker compose build --build-arg INSTALL_GIS=true
docker compose up
```

Services:

- API: `http://localhost:8000`
- API docs: `http://localhost:8000/docs`
- Dashboard: `http://localhost:8501`

## Optional Airflow Orchestration

Airflow provides a production-style control plane for the existing batch pipeline: daily scheduling, task retries, dependency visibility, centralized logs, run history, and final output validation. It is optional and reuses the same Python functions as the local CLI, so `python -m src.pipeline` continues to work unchanged.

The `urbanflow_daily_pipeline` DAG runs:

```text
raw validation -> bronze -> silver -> gold -> GIS -> ML -> Power BI exports -> validation
```

On Windows with Docker Desktop:

```powershell
$env:AIRFLOW_UID = "50000"
$env:URBANFLOW_DATA_MODE = "synthetic"
docker compose -f docker-compose.airflow.yml build
docker compose -f docker-compose.airflow.yml up airflow-init
docker compose -f docker-compose.airflow.yml up -d airflow-webserver airflow-scheduler
```

Open `http://localhost:8080` with the local demo credentials `admin` / `admin`, then unpause and trigger the DAG. See the complete [Airflow Guide](airflow/README.md) for real-data mode, optional GIS installation, CLI commands, logs, validation behavior, and shutdown instructions.

## Optional Kafka Streaming

The streaming layer simulates live taxi, weather, and transit-delay events through Kafka-compatible Redpanda without changing the batch pipeline. A mobility consumer maintains atomic demand, congestion, H3, and latest-event snapshots for FastAPI and the Streamlit **Live Mobility** page.

On Windows with Docker Desktop:

```powershell
python -m pip install -r requirements-streaming.txt
docker compose -f docker-compose.streaming.yml up -d
```

Run these in separate PowerShell windows:

```powershell
python -m streaming.consumers.mobility_event_consumer
python -m streaming.producers.taxi_event_producer --interval 1
python -m streaming.producers.weather_event_producer --interval 10
python -m streaming.producers.transit_delay_producer --interval 5
```

View Redpanda Console at `http://localhost:8081`, the live dashboard at `http://localhost:8501`, and live API responses under `/live/*`. See the complete [Streaming Guide](streaming/README.md) for topic details, finite demo runs, smoke tests, output files, and reset commands.

## UrbanFlow Copilot

UrbanFlow Copilot answers common mobility questions from local CSV marts under `outputs/powerbi/`. It always performs a grounded local analysis first. With no API key, it uses deterministic rules; when an OpenAI or Gemini key is available, the selected provider can refine that grounded answer.

No key is required:

```powershell
python -m src.pipeline --data-mode synthetic
uvicorn src.api.main:app --reload --port 8000
streamlit run src/dashboard/app.py
```

Open the **UrbanFlow Copilot** Streamlit page or call the API:

```powershell
$body = @{
  question = "Which zones have the highest demand?"
  max_results = 5
} | ConvertTo-Json

Invoke-RestMethod `
  -Method Post `
  -Uri "http://localhost:8000/copilot/ask" `
  -ContentType "application/json" `
  -Body $body
```

Supported local analyses include:

- `Which zones have the highest demand?`
- `Why is congestion increasing?`
- `Which weather condition affects trip duration most?`
- `What are the top congestion hotspots?`

### Optional AI Provider Setup

Copy the environment template and add a key only to your local `.env` file:

```powershell
Copy-Item .env.example .env
```

Then start FastAPI with the environment file:

```powershell
uvicorn src.api.main:app --reload --port 8000 --env-file .env
```

Alternatively, set environment variables for the current PowerShell session:

```powershell
$env:URBANFLOW_COPILOT_PROVIDER = "openai" # or gemini, local, auto
$env:OPENAI_API_KEY = "your-local-key"
# $env:GEMINI_API_KEY = "your-local-key"
```

Never commit `.env` or API keys. `.env` is ignored by Git, while `.env.example` contains names and blank values only. Model names are configurable through `OPENAI_MODEL` and `GEMINI_MODEL` so provider model changes do not require source edits.

### Copilot Limitations

- The local fallback recognizes a focused set of mobility intents; it is not a general SQL or dataframe agent.
- Answers depend on the latest generated gold CSVs and can be stale until the batch pipeline is rerun.
- Congestion and weather explanations are descriptive associations, not causal conclusions.
- External providers receive the user's question, grounded aggregate answer, and source-table names when a key is enabled. Raw trip rows and API keys are not included in the prompt.
- Provider availability, model names, quotas, costs, and response behavior are controlled by the provider.
- Provider errors automatically return the local rule-based answer, which may be less conversational but remains reproducible.

## API Endpoints

- `GET /health`
- `GET /zones/demand?limit=25`
- `POST /predict/demand`
- `GET /congestion/top-zones?limit=10`
- `GET /geo/h3-demand?limit=100`
- `GET /geo/congestion-hotspots?limit=100`
- `GET /geo/od-flows?limit=100`
- `GET /live/demand?limit=100`
- `GET /live/congestion?limit=100`
- `GET /live/events/latest?limit=25`
- `POST /copilot/ask`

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
  gold_h3_demand.csv
  gold_zone_heatmap.csv
  gold_congestion_hotspots.csv
  gold_od_flows.csv
```

Import these files into Power BI Desktop and relate them by `pickup_zone` and `pickup_hour_ts`.

See the complete [Power BI Dashboard Guide](docs/powerbi_dashboard_guide.md) for CSV connection steps, data modeling, DAX measures, and the three-page report specification.

## Demo Preview

The repository includes a [Demo Assets Checklist](docs/demo_assets_checklist.md) with Windows capture instructions, quality standards, and standardized filenames. Image links below are intentional placeholders until the corresponding UrbanFlow view has been captured.

| Demo asset | Placeholder | Status |
| --- | --- | --- |
| Streamlit dashboard | [`streamlit-dashboard.png`](docs/screenshots/streamlit-dashboard.png) | Ready to capture |
| GIS demand heatmap | [`gis-demand-heatmap.png`](docs/screenshots/gis-demand-heatmap.png) | ✅ Generated |
| FastAPI Swagger | [`fastapi-swagger.png`](docs/screenshots/fastapi-swagger.png) | Ready to capture |
| MLflow experiment comparison | [`mlflow-experiment.png`](docs/screenshots/mlflow-experiment.png) | Ready after training |
| Power BI dashboard | [`powerbi-dashboard.png`](docs/screenshots/powerbi-dashboard.png) | Build from the Power BI guide |
| Pipeline folders and outputs | [`pipeline-folders-output.png`](docs/screenshots/pipeline-folders-output.png) | Ready to capture |
| Airflow DAG | [`airflow-dag.png`](docs/screenshots/airflow-dag.png) | Ready after optional Airflow start |
| Kafka streaming logs | [`kafka-streaming-logs.png`](docs/screenshots/kafka-streaming-logs.png) | Ready after optional Redpanda start |

Planned short demos:

- [`streamlit-dashboard-tour.gif`](docs/gifs/streamlit-dashboard-tour.gif)
- [`pipeline-run.gif`](docs/gifs/pipeline-run.gif)
- [`gis-map-interaction.gif`](docs/gifs/gis-map-interaction.gif)

## Next Steps

### 1. **Explore the Interactive Dashboard**
```bash
streamlit run src/dashboard/app.py
```
Open [http://localhost:8501](http://localhost:8501) and browse:
- **Overview** → KPIs, demand trends, revenue forecast
- **Geospatial Analytics** → Interactive maps, H3 cell demand, congestion heatmaps
- **Model Insights** → Feature importance, prediction form, model diagnostics
- **UrbanFlow Copilot** → Ask mobility questions in natural language

### 2. **Start the FastAPI Server**
```bash
uvicorn src.api.main:app --reload --port 8000
```
- API docs: [http://localhost:8000/docs](http://localhost:8000/docs)
- Health check: `curl http://localhost:8000/health`
- Try prediction: `POST /predict/demand` with the example payload from API Endpoints section

### 3. **View MLflow Experiment Tracking**
```bash
mlflow ui --backend-store-uri ./mlruns
```
Open [http://localhost:5000](http://localhost:5000) to compare baseline vs. Random Forest models:
- Metrics: MAE, RMSE, R2, training/test row counts
- Feature importance: Ranked features by normalized importance

### 4. **Work with Real Data**
Place your NYC TLC, NOAA weather, and optional MTA transit CSV or Parquet files in:
```
data/raw/taxi/
data/raw/weather/
data/raw/transit/  (optional)
```
Then run:
```bash
python -m src.pipeline --data-mode real
```

### 5. **Deploy with Docker**
```bash
docker compose up --build
```
Services will start on:
- API: `http://localhost:8000`
- Dashboard: `http://localhost:8501`

### 6. **Enable Optional Streaming**
```bash
python -m pip install -r requirements-streaming.txt
docker compose -f docker-compose.streaming.yml up -d

# In separate terminals:
python -m streaming.producers.taxi_event_producer --interval 1
python -m streaming.producers.weather_event_producer --interval 10
```
Then view **Live Mobility** page in the dashboard.

### 7. **Run with Airflow Orchestration**
See [Airflow Guide](airflow/README.md) for production scheduling and DAG visualization on Windows Docker Desktop.

## Troubleshooting

### Maps not generating?
Ensure GIS dependencies are installed:
```bash
pip install -r requirements-gis.txt
python -m src.pipeline --data-mode synthetic
# Check outputs/maps/ for HTML files
```

### Pipeline slow or memory-heavy?
- Reduce sample size by editing `src/ingestion/generate_synthetic.py`
- Use `--h3-resolution 6` for faster H3 computation
- For large real data, consider using PySpark: `pip install -r requirements-spark.txt`

### Dashboard not loading?
- Ensure port 8501 is not in use: `netstat -ano | findstr :8501` (Windows)
- Clear Streamlit cache: `rm -r ~/.streamlit/`
- Reinstall: `pip install --upgrade streamlit`

## Resume Bullet Points

- Built an end-to-end urban mobility analytics platform using Python, PySpark-ready Delta Lake-style layers, FastAPI, Streamlit, scikit-learn, MLflow, and Docker.
- Designed bronze, silver, and gold data pipelines for NYC-style taxi trips, weather, and transit delay data with data quality cleaning and feature engineering.
- Developed a demand prediction model with experiment tracking and exposed model inference through a production-style FastAPI endpoint.
- Benchmarked a mean baseline against Random Forest with MLflow-tracked MAE, RMSE, and R2, plus exported feature-importance artifacts and documented model limitations.
- Created Power BI-ready gold exports and an interactive Streamlit dashboard for demand, congestion, and operational KPIs.
- Engineered optional H3-based GIS analytics, Folium heatmaps, congestion hotspots, and origin-destination flow APIs while preserving a lightweight non-GIS execution path.
- Added an optional Kafka-compatible Redpanda layer with realistic event producers, stateful live aggregation, atomic serving snapshots, APIs, and real-time dashboard views.
- Built a grounded mobility Copilot over local gold marts with deterministic analytics, optional OpenAI/Gemini refinement, API serving, and automatic provider fallback.

## Notes

The first version is intentionally local-first. It uses pandas for reliable laptop execution while keeping the folder conventions and Spark utility needed to extend the project to PySpark and Delta Lake on larger data.
