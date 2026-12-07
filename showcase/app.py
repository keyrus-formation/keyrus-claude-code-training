"""RetailCo, finished: the application participants build over the four half-days, running.

    streamlit run showcase/app.py       # needs pip install -e ".[app,ds,api]"; first launch ~30 s

- Data engineering: the warehouse built by the fixed dbt pipeline (showcase/build.py, its own file).
- Backend: the solution FastAPI app, served for real on http://127.0.0.1:8765 (open /docs).
- Front-end: the solution Streamlit sales dashboard, plus the retention page of the case study,
  which calls the API and shows the churn model's scores (data science).
Nothing here touches data/retail.duckdb or the shipped code participants work on.
"""

from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path

import httpx
import streamlit as st
import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # so `showcase.build` imports when run by streamlit
from showcase.build import API, DB, build, solution_module  # noqa: E402


@st.cache_resource(show_spinner="First launch: loading the raw files, dbt build, training the churn model…")
def warehouse() -> str:
    return str(DB if DB.exists() else build())


@st.cache_resource(show_spinner="Starting the RetailCo API…")
def start_api() -> bool:
    os.environ["DUCKDB_PATH"] = warehouse()
    server = uvicorn.Server(uvicorn.Config(solution_module("api").app, host="127.0.0.1",
                                           port=8765, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(50):
        try:
            return httpx.get(f"{API}/health").status_code == 200
        except httpx.TransportError:
            time.sleep(0.1)
    return False


os.environ["DUCKDB_PATH"] = warehouse()  # the dashboard reads it
api_up = st.session_state["api_up"] = start_api()


with st.sidebar:
    st.markdown("**RetailCo, finished**")
    st.markdown(f"Backend: {'🟢' if api_up else '🔴'} [{API}/docs]({API}/docs)")
    st.caption("Built by the participants over four half-days with Claude Code.")

st.navigation([
    st.Page(ROOT / "solutions" / "app" / "dashboard.py", title="Sales dashboard", icon="📊", default=True),
    st.Page(ROOT / "showcase" / "retention.py", title="Retention campaign", icon="🎯"),
]).run()
