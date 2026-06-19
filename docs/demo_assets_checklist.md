# UrbanFlow AI Demo Assets Checklist

Use this checklist to build a consistent visual portfolio for the repository, resume links, project walkthroughs, and social posts. Store static images in `docs/screenshots/` and short demonstrations in `docs/gifs/`.

Do not commit credentials, local usernames, private filesystem paths, API keys, proprietary datasets, or browser bookmarks. Synthetic UrbanFlow data is preferred for public captures.

## Asset Inventory

| Asset | Target file | Capture focus | Current readiness |
| --- | --- | --- | --- |
| Streamlit dashboard | `docs/screenshots/streamlit-dashboard.png` | KPIs, demand-by-zone chart, and congestion trend | Ready after pipeline run |
| GIS heatmap | `docs/screenshots/gis-demand-heatmap.png` | Geospatial Analytics demand heatmap and H3 context | Requires optional GIS packages |
| FastAPI Swagger | `docs/screenshots/fastapi-swagger.png` | `/health`, `/predict/demand`, and `/geo/*` endpoints | Ready after API start |
| MLflow experiment | `docs/screenshots/mlflow-experiment.png` | Baseline and Random Forest nested runs with MAE/RMSE/R2 | Ready after model training |
| Power BI dashboard | `docs/screenshots/powerbi-dashboard.png` | Executive Overview page with KPI cards, trend, zone chart, and map | Build using the Power BI guide |
| Pipeline folders/output | `docs/screenshots/pipeline-folders-output.png` | Bronze/silver/gold folders and Power BI/model outputs | Ready after pipeline run |
| Airflow DAG | `docs/screenshots/airflow-dag.png` | Successful UrbanFlow DAG graph/grid view | Future asset; Airflow is not currently implemented |
| Kafka streaming logs | `docs/screenshots/kafka-streaming-logs.png` | Producer/consumer events with timestamps and clean logs | Future asset; Kafka is not currently implemented |

Optional GIFs:

| Demo | Target file | Suggested length |
| --- | --- | --- |
| Dashboard walkthrough | `docs/gifs/streamlit-dashboard-tour.gif` | 10-20 seconds |
| Pipeline execution | `docs/gifs/pipeline-run.gif` | 8-15 seconds |
| GIS interaction | `docs/gifs/gis-map-interaction.gif` | 8-15 seconds |

## Capture Prerequisites

Generate current artifacts:

```powershell
python -m src.pipeline --data-mode synthetic --h3-resolution 8
```

Install GIS packages when capturing Folium/H3 views:

```powershell
python -m pip install -r requirements-gis.txt
python -m src.pipeline --data-mode synthetic --h3-resolution 8
```

Start each local application in a separate PowerShell window:

```powershell
uvicorn src.api.main:app --reload --port 8000
```

```powershell
streamlit run src/dashboard/app.py
```

```powershell
mlflow ui --backend-store-uri ./mlruns --port 5000
```

Open:

- Streamlit: `http://localhost:8501`
- FastAPI Swagger: `http://localhost:8000/docs`
- MLflow: `http://localhost:5000`

## Windows Screenshot Workflow

### Quick region capture

1. Arrange the application so the important content fits without overlapping panels.
2. Press `Win + Shift + S` to open Snipping Tool.
3. Choose **Rectangular mode** or **Window mode**.
4. Capture only the application content; exclude the taskbar, unrelated tabs, notifications, and personal profile details.
5. Select the Snipping Tool notification, then save as PNG using the exact filename from the asset inventory.

### Full-page browser capture

For Streamlit, Swagger, and MLflow pages in Edge or Chrome:

1. Press `F12` to open Developer Tools.
2. Press `Ctrl + Shift + P` inside Developer Tools.
3. Type `Capture full size screenshot` and select the command.
4. Move and rename the downloaded PNG into `docs/screenshots/`.
5. Close Developer Tools and verify that tooltips, menus, and loading indicators did not obscure the page.

### Power BI capture

1. Open the report in Power BI Desktop and select the intended report page.
2. Collapse the **Filters**, **Data**, and **Visualizations** panes unless they are part of the story.
3. Set **View > Page view > Fit to page**.
4. Use `Win + Shift + S` in Window or Rectangular mode.
5. Save the overview as `docs/screenshots/powerbi-dashboard.png`.
6. Additional page captures can use the filenames listed in `docs/powerbi_dashboard_guide.md`.

### Pipeline output capture

Run these commands in Windows Terminal:

```powershell
tree data /F
tree outputs /F
```

Use a clean terminal profile, increase the font size, hide unrelated command history, and capture the relevant folder trees. File Explorer can also be used in Details view with the project root visible and personal parent directories cropped out.

### GIF capture

Use ScreenToGif, ShareX, or another trusted Windows recorder:

1. Record a focused application region at 10-15 FPS.
2. Keep the recording under 20 seconds.
3. Remove idle frames and accidental cursor movement.
4. Resize to approximately 1200 pixels wide.
5. Export to `docs/gifs/` using the standardized filename.
6. Aim for a file smaller than 10 MB so GitHub renders it quickly.

## Asset-Specific Checklist

### Streamlit dashboard

- Show all four KPI cards.
- Keep the demand-by-zone chart readable.
- Include part of the congestion trend or prediction form.
- Use synthetic data unless the real dataset is approved for publication.

### GIS heatmap

- Install `requirements-gis.txt` and rerun the pipeline first.
- Open the **Geospatial Analytics** page and select **Demand Heatmap**.
- Ensure NYC is centered and the heat layer is visible.
- Avoid capturing an empty-map fallback message.

### FastAPI Swagger

- Expand one analytics endpoint and one geospatial endpoint.
- Show a successful `200` response when practical.
- Collapse schemas that add noise.

### MLflow experiment

- Select the `urbanflow-demand-prediction` experiment.
- Show the baseline and Random Forest child runs.
- Include MAE, RMSE, and R2 columns.
- Keep the synthetic-data limitation visible in the surrounding README/demo narrative.

### Power BI dashboard

- Follow `docs/powerbi_dashboard_guide.md`.
- Capture the Executive Overview at minimum.
- Confirm cards reconcile with `kpis.csv` before capture.
- Label the dataset as synthetic or real.

### Pipeline folders/output

- Show bronze, silver, and gold directories.
- Show `outputs/powerbi/`, `outputs/model/`, and `outputs/maps/` where available.
- Do not expose the absolute path if it contains a personal username.

### Airflow and Kafka

- Do not fabricate these screenshots from unrelated projects.
- Capture them only after UrbanFlow has working Airflow/Kafka modules.
- Airflow should show successful task states for the actual UrbanFlow DAG.
- Kafka logs should show real UrbanFlow event schemas with secrets and personal data removed.

## Quality Gate

- PNG resolution is at least 1440 x 900 for full-page captures.
- Text is readable at GitHub preview size.
- Colors and data are consistent across screenshots.
- No loading spinners, error banners, broken maps, or clipped labels are visible.
- No credentials, private paths, tokens, or personal browser UI are present.
- Filenames exactly match this checklist.
- Every committed asset is referenced from README or another document.
- GIFs are short, stable, and below the repository size target.
