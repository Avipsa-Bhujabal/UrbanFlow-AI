from __future__ import annotations

import streamlit as st
import streamlit.components.v1 as components

from src.utils.io import read_table
from src.utils.paths import GOLD_DIR, MAPS_DIR


st.set_page_config(page_title="UrbanFlow GIS", page_icon="U", layout="wide")
st.title("Geospatial Analytics")


@st.cache_data
def load_geospatial_tables():
    return {
        "h3_demand": read_table(GOLD_DIR / "gold_h3_demand"),
        "hotspots": read_table(GOLD_DIR / "gold_congestion_hotspots"),
        "od_flows": read_table(GOLD_DIR / "gold_od_flows"),
    }


def render_map(file_name: str, height: int = 590) -> None:
    path = MAPS_DIR / file_name
    if path.exists():
        components.html(path.read_text(encoding="utf-8"), height=height, scrolling=False)
    else:
        st.info("Install the optional GIS dependencies and rerun the pipeline to generate this map.")


tables = load_geospatial_tables()
demand_tab, congestion_tab, cells_tab, flows_tab = st.tabs(
    ["Demand Heatmap", "Congestion Hotspots", "Top H3 Cells", "OD Flows"]
)

with demand_tab:
    render_map("demand_heatmap.html")

with congestion_tab:
    render_map("congestion_hotspots.html")

with cells_tab:
    st.dataframe(
        tables["h3_demand"][
            ["pickup_h3", "demand", "congestion_score", "avg_trip_duration", "pickup_latitude", "pickup_longitude"]
        ].head(100),
        hide_index=True,
        use_container_width=True,
    )

with flows_tab:
    render_map("od_flows.html", height=500)
    st.dataframe(
        tables["od_flows"][
            ["pickup_zone", "dropoff_zone", "pickup_h3", "dropoff_h3", "trip_count", "avg_trip_duration"]
        ].head(100),
        hide_index=True,
        use_container_width=True,
    )
