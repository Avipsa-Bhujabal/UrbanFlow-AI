# UrbanFlow AI Power BI Dashboard Guide

This guide turns the CSV marts in `outputs/powerbi/` into a three-page Power BI report for mobility operations, demand analysis, congestion monitoring, and model interpretation. A `.pbix` file is not required; the report can be reproduced from the instructions below.

## 1. Generate the Source Files

From the project root, run:

```bash
python -m src.pipeline --data-mode synthetic
```

For real input files, use:

```bash
python -m src.pipeline --data-mode real
```

The report uses these existing exports:

| File | Purpose |
| --- | --- |
| `kpis.csv` | Pre-aggregated executive totals |
| `feature_table.csv` | Trip-level fact table with time, weather, fares, coordinates, H3, and congestion |
| `demand_hourly.csv` | Hourly demand by pickup zone |
| `demand_by_zone.csv` | Zone-level demand, duration, fare, distance, and congestion |
| `congestion_top_zones.csv` | Ranked congested zones |
| `gold_zone_heatmap.csv` | Zone latitude/longitude for map visuals |
| `gold_h3_demand.csv` | H3-cell demand and congestion |
| `gold_congestion_hotspots.csv` | Ranked H3 congestion hotspots |
| `gold_od_flows.csv` | Origin-destination route flow aggregates |

The optional `outputs/model/feature_importance.csv` artifact can be imported for the model-insights visual.

## 2. Connect Power BI to the CSV Exports

1. Open Power BI Desktop and select **Home > Get data > Text/CSV**.
2. Select one CSV from `outputs/powerbi/`, choose **Transform Data**, and name the query after the file without `.csv`.
3. Repeat for each file listed above. Import the files individually because their schemas differ; do not use the automatic folder **Combine Files** action.
4. Optionally import `outputs/model/feature_importance.csv` as `feature_importance`.
5. In Power Query, assign these data types:
   - Datetime: `pickup_datetime`, `dropoff_datetime`, `pickup_hour_ts`, `timestamp`
   - Whole number: `trip_id`, `passenger_count`, `pickup_hour`, `day_of_week`, flags, `demand`, `demand_by_zone`, `trip_count`
   - Decimal number: latitude/longitude, fare, distance, duration, temperature, precipitation, congestion, importance
   - Text: zones, weather condition, H3 cells, source file
6. Add a `Pickup Date` column to `feature_table` and `demand_hourly` using **Date > Date Only** from the pickup timestamp.
7. Select **Close & Apply**.

For refreshes, keep the repository in a stable path. After rerunning the pipeline, select **Home > Refresh** in Power BI. In Power BI Service, configure an on-premises data gateway or move the CSVs to SharePoint/OneDrive for scheduled refresh.

## 3. Recommended Data Model

Create a zone dimension:

```DAX
DimZone =
DISTINCT (
    UNION (
        SELECTCOLUMNS ( demand_by_zone, "Zone", demand_by_zone[pickup_zone] ),
        SELECTCOLUMNS ( gold_od_flows, "Zone", gold_od_flows[pickup_zone] ),
        SELECTCOLUMNS ( gold_od_flows, "Zone", gold_od_flows[dropoff_zone] )
    )
)
```

Create a date dimension after adding `Pickup Date` in Power Query:

```DAX
DimDate =
CALENDAR (
    MIN ( demand_hourly[Pickup Date] ),
    MAX ( demand_hourly[Pickup Date] )
)
```

Create one-to-many relationships from `DimZone[Zone]` to the pickup-zone fields in `feature_table`, `demand_hourly`, `demand_by_zone`, and `gold_zone_heatmap`. Relate `DimDate[Date]` to the `Pickup Date` columns in `feature_table` and `demand_hourly`. Keep the aggregate H3 and OD tables independent unless a visual specifically needs cross-filtering; this avoids ambiguous relationships.

For OD analysis, use `gold_od_flows[pickup_zone]` and `gold_od_flows[dropoff_zone]` directly as visual-level filters or create separate `DimOriginZone` and `DimDestinationZone` role-playing dimensions.

## 4. Suggested DAX Measures

Create these measures in a dedicated `Measures` table or the relevant fact table:

```DAX
Total Trips = DISTINCTCOUNT ( feature_table[trip_id] )

Total Demand = SUM ( demand_hourly[demand] )

Unique Pickup Zones = DISTINCTCOUNT ( feature_table[pickup_zone] )

Average Trip Duration = AVERAGE ( feature_table[trip_duration_min] )

Average Fare = AVERAGE ( feature_table[fare_amount] )

Total Fare = SUM ( feature_table[fare_amount] )

Average Distance = AVERAGE ( feature_table[trip_distance] )

Weighted Congestion Score =
DIVIDE (
    SUMX ( demand_hourly, demand_hourly[demand] * demand_hourly[congestion_score] ),
    [Total Demand]
)

Rush Hour Trips =
CALCULATE ( [Total Trips], feature_table[rush_hour_flag] = 1 )

Rush Hour Share = DIVIDE ( [Rush Hour Trips], [Total Trips] )

Weekend Trips =
CALCULATE ( [Total Trips], feature_table[is_weekend] = 1 )

Weekend Share = DIVIDE ( [Weekend Trips], [Total Trips] )

Zone Demand Share =
DIVIDE (
    SUM ( demand_by_zone[demand_by_zone] ),
    CALCULATE ( SUM ( demand_by_zone[demand_by_zone] ), ALL ( DimZone ) )
)

Zone Demand Rank =
RANKX (
    ALL ( DimZone[Zone] ),
    CALCULATE ( SUM ( demand_by_zone[demand_by_zone] ) ),
    , DESC, Dense
)

OD Trips = SUM ( gold_od_flows[trip_count] )

Demand Previous Day =
CALCULATE ( [Total Demand], DATEADD ( DimDate[Date], -1, DAY ) )

Demand Day-over-Day % =
DIVIDE ( [Total Demand] - [Demand Previous Day], [Demand Previous Day] )
```

Format duration as one decimal place, fares as currency, shares as percentages, and demand/trip measures as whole numbers.

## Page 1: Executive Overview

### KPIs

- **Total Trips**: `[Total Trips]`
- **Total Fare**: `[Total Fare]`
- **Average Trip Duration**: `[Average Trip Duration]`
- **Weighted Congestion Score**: `[Weighted Congestion Score]`
- **Unique Pickup Zones**: `[Unique Pickup Zones]`
- **Demand Day-over-Day %**: `[Demand Day-over-Day %]`

### Visuals to Create

1. **KPI cards** using the measures above. Use restrained conditional formatting for demand change and congestion.
2. **Hourly demand line chart**:
   - X-axis: `demand_hourly[pickup_hour_ts]`
   - Y-axis: `[Total Demand]`
   - Legend or small multiples: `demand_hourly[pickup_zone]` when a zone comparison is needed
3. **Top zones horizontal bar chart**:
   - Y-axis: `demand_by_zone[pickup_zone]`
   - X-axis: `demand_by_zone[demand_by_zone]`
   - Tooltip: average fare, duration, distance, congestion
   - Visual filter: Top 10 by demand
4. **Demand by weather stacked column chart**:
   - X-axis: `demand_hourly[weather_condition]`
   - Y-axis: `[Total Demand]`
   - Legend: `demand_hourly[rush_hour_flag]`
5. **Zone demand bubble map**:
   - Latitude/longitude: `gold_zone_heatmap[latitude]`, `gold_zone_heatmap[longitude]`
   - Bubble size: `gold_zone_heatmap[demand]`
   - Color saturation: `gold_zone_heatmap[congestion_score]`
   - Tooltip: pickup zone, demand, duration, congestion

### Recommended Filters

- Date range: `DimDate[Date]`
- Pickup zone: `DimZone[Zone]`
- Weather condition: `demand_hourly[weather_condition]`
- Rush hour: `demand_hourly[rush_hour_flag]`
- Weekend: `demand_hourly[is_weekend]`

### Business Questions Answered

- How much mobility activity occurred, and how is it changing?
- Which zones contribute the largest share of demand and fares?
- When does demand peak?
- How do weather and rush-hour conditions affect system activity?
- Where are demand and congestion concentrated geographically?

## Page 2: Zone Demand & Congestion

### KPIs

- Selected-zone demand: `SUM(demand_by_zone[demand_by_zone])`
- Zone demand share: `[Zone Demand Share]`
- Zone demand rank: `[Zone Demand Rank]`
- Average trip duration: `AVERAGE(demand_by_zone[avg_trip_duration])`
- Average congestion: `AVERAGE(demand_by_zone[congestion_score])`
- OD trips: `[OD Trips]`

### Visuals to Create

1. **Congestion hotspot map**:
   - Latitude/longitude: `gold_congestion_hotspots[latitude]`, `gold_congestion_hotspots[longitude]`
   - Size: `gold_congestion_hotspots[demand]`
   - Color: `gold_congestion_hotspots[congestion_score]`
   - Tooltip: H3 cell, demand, duration, congestion
2. **Demand versus congestion scatter plot**:
   - X-axis: `demand_by_zone[demand_by_zone]`
   - Y-axis: `demand_by_zone[congestion_score]`
   - Size: `demand_by_zone[avg_fare]`
   - Details: `demand_by_zone[pickup_zone]`
3. **Zone comparison matrix**:
   - Rows: `demand_by_zone[pickup_zone]`
   - Values: demand, duration, fare, distance, congestion
   - Conditional formatting: data bars for demand and color scale for congestion
4. **OD flow matrix**:
   - Rows: `gold_od_flows[pickup_zone]`
   - Columns: `gold_od_flows[dropoff_zone]`
   - Values: `[OD Trips]`
5. **Top route flow bar chart**:
   - Axis: a Power Query concatenation of pickup and dropoff zones, named `OD Route`
   - Value: `gold_od_flows[trip_count]`
   - Tooltip: duration, fare, pickup H3, dropoff H3
   - Visual filter: Top 15 by trip count
6. **H3 demand table**:
   - Fields: pickup H3, demand, congestion, duration, latitude, longitude
   - Sort: demand descending

### Recommended Filters

- Pickup zone and destination zone
- H3 cell
- Date range
- Congestion score range
- Minimum route trip count
- Rush-hour and weekend flags

### Business Questions Answered

- Which zones combine high demand with high congestion?
- Which H3 cells are operational hotspots inside a zone?
- Which origin-destination routes carry the most trips?
- Where might dispatching, curb management, or transit coordination have the greatest impact?
- Are long trip times driven by distance, congestion, or route concentration?

## Page 3: Forecasting & Model Insights

### KPIs

- Current filtered demand: `[Total Demand]`
- Previous-day demand: `[Demand Previous Day]`
- Demand change: `[Demand Day-over-Day %]`
- Rush-hour share: `[Rush Hour Share]`
- Weekend share: `[Weekend Share]`
- Weighted congestion: `[Weighted Congestion Score]`

### Visuals to Create

1. **Observed demand trend with forecast**:
   - X-axis: `demand_hourly[pickup_hour_ts]`
   - Y-axis: `[Total Demand]`
   - In the Analytics pane, add a forecast after selecting one zone or an aggregate series
2. **Hourly and weekday demand heat matrix**:
   - Rows: `demand_hourly[day_of_week]`
   - Columns: `demand_hourly[pickup_hour]`
   - Values: `[Total Demand]`
   - Conditional formatting: sequential color scale
3. **Demand driver decomposition tree**:
   - Analyze: `[Total Demand]`
   - Explain by: weather condition, rush-hour flag, weekend flag, pickup zone, hour, day of week
4. **Demand versus congestion scatter plot**:
   - X-axis: `demand_hourly[congestion_score]`
   - Y-axis: `demand_hourly[demand]`
   - Legend: weather condition
   - Play axis or small multiples: pickup hour
5. **Feature importance bar chart** (optional model artifact):
   - Y-axis: `feature_importance[feature]`
   - X-axis: `feature_importance[importance]`
   - Tooltip: source feature and rank
   - Filter: Top 15 by importance
6. **Model evaluation note/card**:
   - Display the latest README/MLflow comparison: mean baseline RMSE `0.4872`, Random Forest RMSE `0.4961`
   - Clearly label these as synthetic-data results rather than production performance

### Recommended Filters

- Date range
- Pickup zone
- Pickup hour and day of week
- Weather condition
- Rush-hour and weekend flags
- H3 cell for local demand investigation

### Business Questions Answered

- What demand pattern should planners expect by hour and day?
- Which factors are most associated with demand variation?
- How does congestion move with observed demand?
- Does the Random Forest outperform a simple baseline?
- Where should richer data or additional features be prioritized before production forecasting?

## 5. Report Design and Validation Checklist

- Use a consistent color scale: demand in blue/teal, congestion in amber/red, neutral KPIs in charcoal.
- Keep page-level slicers in the same location on all three pages and sync date/zone slicers.
- Add tooltip pages for zone and H3 details instead of overcrowding maps.
- Confirm `[Total Trips]` equals the trip count in `kpis.csv` when no filters are active.
- Confirm summed `demand_hourly[demand]` equals the number of trip rows in `feature_table`.
- Confirm OD trip totals reconcile to the source feature table for the same filter context.
- Label synthetic and real-data reports clearly.
- Hide technical columns that report users do not need, such as source filenames and duplicate timestamps.

## 6. Screenshot Checklist

After building the report, export or capture these pages for the repository:

```text
docs/screenshots/powerbi-executive-overview.png
docs/screenshots/powerbi-zone-demand-congestion.png
docs/screenshots/powerbi-forecasting-model-insights.png
```
