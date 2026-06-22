from __future__ import annotations

import json
import time

import pandas as pd
import plotly.express as px
import streamlit as st

from src.utils.paths import (
    LATEST_EVENTS_PATH,
    LIVE_CONGESTION_PATH,
    LIVE_DEMAND_PATH,
    LIVE_H3_DEMAND_PATH,
)


st.set_page_config(page_title="UrbanFlow Live", page_icon="U", layout="wide")
st.title("Live Mobility")


def read_csv_snapshot(path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except (pd.errors.EmptyDataError, OSError):
        return pd.DataFrame()


def read_latest_events() -> dict:
    if not LATEST_EVENTS_PATH.exists() or LATEST_EVENTS_PATH.stat().st_size == 0:
        return {"generated_at": None, "event_count": 0, "events": []}
    try:
        return json.loads(LATEST_EVENTS_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"generated_at": None, "event_count": 0, "events": []}


refresh_col, status_col = st.columns([1, 4])
with refresh_col:
    refresh = st.button("Refresh", type="primary", use_container_width=True)
with status_col:
    auto_refresh = st.toggle("Auto refresh every 5 seconds", value=False)

if refresh:
    st.rerun()

demand = read_csv_snapshot(LIVE_DEMAND_PATH)
congestion = read_csv_snapshot(LIVE_CONGESTION_PATH)
h3_demand = read_csv_snapshot(LIVE_H3_DEMAND_PATH)
latest = read_latest_events()

if demand.empty and congestion.empty and not latest["events"]:
    st.info(
        "No live snapshots are available. Start Redpanda, the mobility consumer, and one or more producers "
        "using the commands in streaming/README.md."
    )
else:
    total_events = int(latest.get("event_count", len(latest.get("events", []))))
    total_demand = int(demand["demand"].sum()) if not demand.empty else 0
    active_zones = int(demand["pickup_zone"].nunique()) if not demand.empty else 0
    top_congestion = float(congestion["congestion_score"].max()) if not congestion.empty else 0.0

    kpi1, kpi2, kpi3, kpi4 = st.columns(4)
    kpi1.metric("Recent Events", f"{total_events:,}")
    kpi2.metric("Live Taxi Demand", f"{total_demand:,}")
    kpi3.metric("Active Zones", f"{active_zones:,}")
    kpi4.metric("Peak Congestion", f"{top_congestion:.1f}")

    left, right = st.columns(2)
    with left:
        st.subheader("Demand by Zone")
        if demand.empty:
            st.caption("Waiting for taxi events.")
        else:
            demand_chart = px.bar(
                demand.sort_values("demand"),
                x="demand",
                y="pickup_zone",
                orientation="h",
                labels={"demand": "Live trips", "pickup_zone": "Pickup zone"},
            )
            st.plotly_chart(demand_chart, use_container_width=True)

    with right:
        st.subheader("Congestion by Zone")
        if congestion.empty:
            st.caption("Waiting for taxi and transit-delay events.")
        else:
            congestion_chart = px.bar(
                congestion.sort_values("congestion_score"),
                x="congestion_score",
                y="zone",
                orientation="h",
                color="avg_delay_minutes",
                labels={"congestion_score": "Live congestion score", "zone": "Zone"},
            )
            st.plotly_chart(congestion_chart, use_container_width=True)

    map_col, h3_col = st.columns([1.2, 1])
    with map_col:
        st.subheader("Live H3 Demand Map")
        if h3_demand.empty:
            st.caption("Waiting for geocoded taxi events.")
        else:
            map_data = h3_demand[["latitude", "longitude", "demand"]].copy()
            st.map(map_data, latitude="latitude", longitude="longitude", size="demand", use_container_width=True)

    with h3_col:
        st.subheader("Top Live H3 Cells")
        if h3_demand.empty:
            st.caption("No H3 demand yet.")
        else:
            st.dataframe(
                h3_demand[["pickup_h3", "demand", "h3_resolution", "last_updated"]].head(25),
                hide_index=True,
                use_container_width=True,
            )

    st.subheader("Latest Events")
    events = pd.json_normalize(latest.get("events", []))
    if events.empty:
        st.caption("Waiting for events.")
    else:
        preferred = [
            column
            for column in ["event_timestamp", "topic", "event_type", "pickup_zone", "zone", "weather_condition"]
            if column in events.columns
        ]
        remaining = [column for column in events.columns if column not in preferred]
        st.dataframe(events[preferred + remaining].head(50), hide_index=True, use_container_width=True)

if auto_refresh:
    time.sleep(5)
    st.rerun()
