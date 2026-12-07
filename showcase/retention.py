"""Retention campaign (HD4 case study): the CRM's list of customers at risk, from the live API,
with the churn model's score. A page of showcase/app.py."""

from __future__ import annotations

import duckdb
import httpx
import streamlit as st

from showcase.build import API, DB

st.title("Retention campaign")
st.caption("Customers at risk of leaving: no order for 90 days (60 for VIPs) after at least "
           "2 orders in the last 12 months. Reference date 2026-09-01.")
if not st.session_state.get("api_up"):
    st.error(f"The API did not start on {API}: is port 8765 already in use?")
    st.stop()
segment = st.selectbox("Segment", ["All", "B2C", "B2B", "VIP"])
url = f"{API}/customers/at-risk" + ("" if segment == "All" else f"?segment={segment}")
at_risk = httpx.get(url).json()
st.caption(f"Live call to the backend: `GET {url}` · [API documentation]({API}/docs)")

con = duckdb.connect(str(DB), read_only=True)
scores = dict(con.sql("select customer_id, churn_score from marts.churn_scores").fetchall())
auc_model, auc_base = con.execute("select * from marts.churn_model_metrics").fetchone()
cutoff = con.execute("select quantile_cont(churn_score, 0.7) from marts.churn_scores").fetchone()[0]
con.close()
for row in at_risk:
    row["churn_score"] = scores.get(row["customer_id"])

flagged = [r for r in at_risk if r["churn_score"] is not None and r["churn_score"] >= cutoff]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Customers at risk", f"{len(at_risk):,}")
c2.metric("12-month revenue at stake", f"€{sum(r['revenue_last_12m'] for r in at_risk):,.0f}")
c3.metric("Also in the model's top 30%", f"{len(flagged):,}")
c4.metric("Churn model AUC (later date)", f"{auc_model:.2f}", f"{auc_model - auc_base:+.2f} vs recency alone")
st.dataframe(at_risk, hide_index=True, column_config={
    "churn_score": st.column_config.ProgressColumn("Model churn score", min_value=0, max_value=1),
    "revenue_last_12m": st.column_config.NumberColumn("Revenue, last 12 months", format="€%.2f"),
})
st.caption("No name, no email: the CRM tool joins on customer_id. An empty score means no order in "
           "the last 180 days: outside the model's scope, the business rule alone decides.")
