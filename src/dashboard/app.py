from __future__ import annotations

import os

import pandas as pd
import plotly.express as px
import requests
import streamlit as st

from src.models.train import load_model
from src.utils.io import read_table
from src.utils.paths import GOLD_DIR


API_URL = os.getenv("URBANFLOW_API_URL", "http://localhost:8000")

st.set_page_config(page_title="UrbanFlow AI", page_icon="U", layout="wide")
st.title("UrbanFlow AI")
st.caption("City mobility analytics across taxi demand, weather, and transit-style delays.")


@st.cache_data
def load_gold_tables():
    return {
        "kpis": read_table(GOLD_DIR / "kpis"),
        "demand_by_zone": read_table(GOLD_DIR / "demand_by_zone"),
        "demand_hourly": read_table(GOLD_DIR / "demand_hourly"),
        "congestion_top_zones": read_table(GOLD_DIR / "congestion_top_zones"),
    }


tables = load_gold_tables()
kpi = tables["kpis"].iloc[0]

col1, col2, col3, col4 = st.columns(4)
col1.metric("Trips", f"{int(kpi['total_trips']):,}")
col2.metric("Zones", f"{int(kpi['unique_zones']):,}")
col3.metric("Avg Duration", f"{kpi['avg_trip_duration']:.1f} min")
col4.metric("Congestion", f"{kpi['avg_congestion_score']:.1f}")

left, right = st.columns([1.2, 1])
with left:
    st.subheader("Demand by Zone")
    demand_fig = px.bar(
        tables["demand_by_zone"].sort_values("demand_by_zone"),
        x="demand_by_zone",
        y="pickup_zone",
        orientation="h",
        labels={"demand_by_zone": "Trips", "pickup_zone": "Pickup zone"},
    )
    st.plotly_chart(demand_fig, use_container_width=True)

with right:
    st.subheader("Top Congested Zones")
    st.dataframe(
        tables["congestion_top_zones"][["pickup_zone", "congestion_score", "avg_trip_duration", "demand_by_zone"]],
        hide_index=True,
        use_container_width=True,
    )

st.subheader("Congestion Trends")
hourly = tables["demand_hourly"].copy()
hourly["pickup_hour_ts"] = pd.to_datetime(hourly["pickup_hour_ts"])
selected_zones = st.multiselect(
    "Zones",
    sorted(hourly["pickup_zone"].unique()),
    default=list(tables["demand_by_zone"]["pickup_zone"].head(3)),
)
trend = hourly[hourly["pickup_zone"].isin(selected_zones)]
trend_fig = px.line(trend, x="pickup_hour_ts", y="congestion_score", color="pickup_zone")
st.plotly_chart(trend_fig, use_container_width=True)

st.subheader("Demand Prediction")
form_left, form_right = st.columns(2)
with form_left:
    pickup_zone = st.selectbox("Pickup zone", sorted(hourly["pickup_zone"].unique()))
    pickup_hour = st.slider("Pickup hour", 0, 23, 8)
    day_of_week = st.selectbox("Day of week", list(range(7)), format_func=lambda v: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][v])
    weather_condition = st.selectbox("Weather", sorted(hourly["weather_condition"].unique()))
with form_right:
    temperature_f = st.number_input("Temperature F", value=48.0)
    precipitation_in = st.number_input("Precipitation inches", min_value=0.0, value=0.0)
    avg_trip_duration = st.number_input("Avg trip duration", min_value=1.0, value=22.0)
    congestion_score = st.number_input("Congestion score", min_value=0.0, value=14.0)

payload = {
    "pickup_zone": pickup_zone,
    "pickup_hour": pickup_hour,
    "day_of_week": day_of_week,
    "is_weekend": int(day_of_week in [5, 6]),
    "rush_hour_flag": int(pickup_hour in [7, 8, 9, 16, 17, 18, 19]),
    "weather_condition": weather_condition,
    "temperature_f": temperature_f,
    "precipitation_in": precipitation_in,
    "avg_trip_duration": avg_trip_duration,
    "congestion_score": congestion_score,
}

if st.button("Predict demand", type="primary"):
    try:
        response = requests.post(f"{API_URL}/predict/demand", json=payload, timeout=5)
        response.raise_for_status()
        st.success(f"Predicted hourly demand: {response.json()['predicted_hourly_demand']}")
    except Exception:
        model = load_model()
        prediction = max(0.0, float(model.predict(pd.DataFrame([payload]))[0]))
        st.success(f"Predicted hourly demand: {prediction:.2f}")
