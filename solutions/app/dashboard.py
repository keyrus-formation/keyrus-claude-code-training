"""RetailCo sales dashboard (app track, case study 4.2).

    streamlit run solutions/app/dashboard.py        # or app/dashboard.py once copied

Reads the local DuckDB warehouse read-only (env DUCKDB_PATH, default data/retail.duckdb).
Revenue: non-cancelled orders, converted to EUR, future-dated anomalies left out.
"""

from __future__ import annotations

import os

import duckdb
import streamlit as st

from retail_pipeline.config import FX_TO_EUR, WAREHOUSE_PATH

DB_PATH = os.getenv("DUCKDB_PATH", str(WAREHOUSE_PATH))
FX_SQL = "case currency " + " ".join(f"when '{c}' then {r}" for c, r in FX_TO_EUR.items()) + " end"

st.set_page_config(page_title="RetailCo sales", layout="wide")
st.title("RetailCo sales")

con = duckdb.connect(DB_PATH, read_only=True)
orders = con.sql(f"""
    select o.order_id, cast(date_trunc('month', o.order_ts) as date) as month, o.channel,
           c.segment, o.total_amount * {FX_SQL} as amount_eur
    from staging.stg_orders o
    left join staging.stg_customers c
        using (customer_id)
    where o.status <> 'cancelled' and o.order_ts <= current_timestamp
""").df()

segments = st.sidebar.multiselect("Segment", sorted(orders["segment"].dropna().unique()))
channels = st.sidebar.multiselect("Channel", sorted(orders["channel"].dropna().unique()))
if segments:
    orders = orders[orders["segment"].isin(segments)]
if channels:
    orders = orders[orders["channel"].isin(channels)]

revenue = orders["amount_eur"].sum()
k1, k2, k3 = st.columns(3)
k1.metric("Revenue (EUR)", f"{revenue:,.0f}")
k2.metric("Orders", f"{len(orders):,}")
k3.metric("Average basket (EUR)", f"{revenue / len(orders):,.2f}" if len(orders) else "–")

st.subheader("Monthly revenue (EUR)")
st.bar_chart(orders.groupby("month")["amount_eur"].sum())

has_mart = con.sql("""select count(*) from information_schema.tables
                      where table_schema = 'marts' and table_name = 'mart_customers_at_risk'""") \
    .fetchall()[0][0]
if has_mart:
    st.subheader("Customers at risk")
    # No personal data on screen: no email, no name.
    at_risk = con.sql("""select customer_id, segment, days_since_last_order, revenue_last_12m
                         from marts.mart_customers_at_risk where is_at_risk
                         order by revenue_last_12m desc""").df()
    r1, r2 = st.columns(2)
    r1.metric("Customers at risk", f"{len(at_risk):,}")
    r2.metric("12-month revenue at stake (EUR)", f"{at_risk['revenue_last_12m'].sum():,.0f}")
    st.bar_chart(at_risk["segment"].value_counts())
    st.dataframe(at_risk, hide_index=True)
else:
    st.caption("Build marts.mart_customers_at_risk (case study) to see customers at risk.")
