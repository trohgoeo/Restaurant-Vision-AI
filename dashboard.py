import os

import streamlit as st
import pandas as pd
import plotly.express as px
import requests
import json

from websockets.sync.client import connect

API_URL = os.getenv("API_URL", "http://127.0.0.1:8001")
WS_URL = os.getenv("WS_URL", "ws://127.0.0.1:8001/ws/occupancy")

st.set_page_config(
    page_title="Restaurant Vision AI",
    page_icon="🍽️",
    layout="wide"
)

st.title("🍽️ Restaurant Vision AI")
st.caption("Restaurant Occupancy & Service Analytics")

# Load historical analytics
@st.cache_data(ttl=5)
def load_analytics():
    results = {}

    for name in ["tables", "events", "sessions"]:
        response = requests.get(
            f"{API_URL}/{name}", timeout=10
        )
        response.raise_for_status()
        results[name] = pd.DataFrame(response.json())

    return results


try:
    analytics = load_analytics()
    tables_df = analytics["tables"]
    events_df = analytics["events"]
    sessions_df = analytics["sessions"]

except Exception as error:
    st.error(f"API connection error: {error}")
    st.stop()


# Metrics
total_tables = len(tables_df)

completed_sessions = (
    int(tables_df["completed_sessions"].sum())
    if not tables_df.empty else 0
)

open_sessions = (
    int(tables_df["open_sessions_at_video_end"].sum())
    if not tables_df.empty else 0
)

if not sessions_df.empty:
    completed = sessions_df[
        (sessions_df["session_status"] == "COMPLETED")
        & (~sessions_df["left_censored"].astype(bool))
    ]
    average_duration = (
        completed["duration_minutes"].mean()
        if not completed.empty else 0
    )
else:
    average_duration = 0

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Tables", total_tables)
c2.metric("Completed Sessions", completed_sessions)
c3.metric("Open Sessions", open_sessions)
c4.metric("Average Seating", f"{average_duration:.2f} min")

st.divider()


# Persistent WebSocket-based occupancy display
if "occupancy_ws" not in st.session_state:
    st.session_state.occupancy_ws = None

if "live_occupancy" not in st.session_state:
    st.session_state.live_occupancy = []

if "ws_status" not in st.session_state:
    st.session_state.ws_status = "Connecting"


def render_live_occupancy():

    ws = st.session_state.occupancy_ws

    # Connect if not already connected
    if ws is None:
        try:
            ws = connect(
                WS_URL,
                open_timeout=5,
                close_timeout=2
            )
            st.session_state.occupancy_ws = ws
            st.session_state.ws_status = "Connected"

        except Exception as error:
            st.session_state.ws_status = "Disconnected"
            st.warning(f"WebSocket connection unavailable: {error}")

    # Receive new occupancy messages
    if ws is not None:
        try:
            message = ws.recv(timeout=0.2)
            data = json.loads(message)

            if data.get("type") == "occupancy_update":
                st.session_state.live_occupancy = data.get("data", [])

        except TimeoutError:
            pass

        except Exception as error:
            st.session_state.ws_status = "Disconnected"
            st.session_state.occupancy_ws = None

            try:
                ws.close()
            except Exception:
                pass

            st.warning(f"Live connection interrupted: {error}")

    st.subheader("Live Table Occupancy")

    if st.session_state.ws_status == "Connected":
        st.success("WebSocket connected")
    else:
        st.error("WebSocket disconnected — reconnecting automatically")

    occupancy = st.session_state.live_occupancy

    if occupancy:
        columns = st.columns(min(3, len(occupancy)))

        for index, row in enumerate(occupancy):
            with columns[index % len(columns)]:
                st.markdown(f"### {row.get('table_id', 'Unknown')}")

                status = row.get("status", "UNKNOWN")

                if status == "OCCUPIED":
                    st.error(f"Status: {status}")
                else:
                    st.success(f"Status: {status}")

                st.metric(
                    "People detected",
                    row.get("people_count", 0)
                )

                st.caption(
                    f"Frame: {row.get('frame_number', 'N/A')}"
                )

                st.caption(
                    f"Video time: {row.get('time_seconds', 0)} sec"
                )
    else:
        st.info("Waiting for occupancy information...")


# Automatic fragment refresh
if hasattr(st, "fragment"):
    @st.fragment(run_every="2s")
    def live_section():
        render_live_occupancy()

    live_section()
else:
    st.warning(
        "Automatic dashboard refresh requires a newer Streamlit version."
    )
    render_live_occupancy()


st.divider()

# Historical analytics
st.subheader("Table Analytics")

if not tables_df.empty:
    left, right = st.columns(2)

    with left:
        fig = px.bar(
            tables_df,
            x="table_id",
            y="completed_sessions",
            title="Completed Sessions by Table"
        )
        st.plotly_chart(fig, use_container_width=True)

    with right:
        fig = px.bar(
            tables_df,
            x="table_id",
            y="average_completed_duration_minutes",
            title="Average Seating Duration"
        )
        st.plotly_chart(fig, use_container_width=True)


st.subheader("Occupancy Event History")

if not events_df.empty:
    st.dataframe(events_df, use_container_width=True)
else:
    st.info("No events available.")

st.subheader("Seating Session History")

if not sessions_df.empty:
    st.dataframe(sessions_df, use_container_width=True)
else:
    st.info("No sessions available.")

if st.button("Refresh historical analytics"):
    st.cache_data.clear()
    st.rerun()

st.caption(
    "Occupancy updates are received from the SQLite-backed API. "
    "The current data represents the processed sample video, "
    "not a live CCTV camera feed."
)
