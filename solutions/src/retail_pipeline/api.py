"""RetailCo API: read-only HTTP access to the warehouse, used by the CRM and the sales dashboard.

    uvicorn retail_pipeline.api:app --reload        # then open http://127.0.0.1:8000/docs

Reads the local DuckDB warehouse read-only (env DUCKDB_PATH, default data/retail.duckdb).
Revenue follows the same rules as the dashboard: non-cancelled orders, converted to EUR,
future-dated anomalies left out. No personal data (name, email) leaves the API.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from typing import Annotated

import duckdb
from fastapi import Depends, FastAPI, HTTPException

from .config import FX_TO_EUR, WAREHOUSE_PATH

app = FastAPI(title="RetailCo API", version="0.2.0")

FX_SQL = ("case o.currency "
          + " ".join(f"when '{c}' then {r}" for c, r in FX_TO_EUR.items()) + " end")


def get_con() -> Iterator[duckdb.DuckDBPyConnection]:
    con = duckdb.connect(os.getenv("DUCKDB_PATH", str(WAREHOUSE_PATH)), read_only=True)
    try:
        yield con
    finally:
        con.close()


Con = Annotated[duckdb.DuckDBPyConnection, Depends(get_con)]


def _one(con: duckdb.DuckDBPyConnection, sql: str, params: list | None = None) -> dict | None:
    row = con.execute(sql, params or []).fetchone()
    return None if row is None else dict(zip([d[0] for d in con.description], row, strict=True))


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/orders/{order_id}")
def get_order(order_id: str, con: Con) -> dict:
    """One order with the amount paid (fct_orders aggregates payments since the HD3 fix)."""
    order = _one(con, "select * from marts.fct_orders where order_id = ?", [order_id])
    if order is None:
        raise HTTPException(404, "order not found")
    return order


@app.get("/customers/at-risk")  # declared before /customers/{customer_id}, which would catch it
def customers_at_risk(con: Con, segment: str | None = None) -> list[dict]:
    """At-risk customers for the CRM campaign, highest revenue first. No personal data."""
    cur = con.execute("""
        select customer_id, segment, days_since_last_order, orders_last_12m,
               round(revenue_last_12m, 2)::double as revenue_last_12m
        from marts.mart_customers_at_risk
        where is_at_risk and (? is null or segment = ?)
        order by revenue_last_12m desc, customer_id""", [segment, segment])
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row, strict=True)) for row in cur.fetchall()]


@app.get("/customers/{customer_id}")
def get_customer(customer_id: str, con: Con) -> dict:
    """Customer profile for the CRM, without personal data."""
    customer = _one(con, """select customer_id, city, segment, signup_date
                            from staging.stg_customers where customer_id = ?""", [customer_id])
    if customer is None:
        raise HTTPException(404, "customer not found")
    return customer


@app.get("/kpis")
def kpis(con: Con, segment: str | None = None, channel: str | None = None) -> dict:
    """Sales KPIs in EUR, optionally filtered by customer segment and sales channel."""
    return _one(con, f"""
        select coalesce(round(sum(o.total_amount * {FX_SQL}), 2), 0)::double as revenue,
               count(*)                                                    as orders,
               round(sum(o.total_amount * {FX_SQL}) / nullif(count(*), 0), 2)::double
                                                                           as average_basket
        from staging.stg_orders o
        left join staging.stg_customers c using (customer_id)
        where o.status <> 'cancelled'
          and o.order_ts <= current_timestamp
          and (? is null or c.segment = ?)
          and (? is null or o.channel = ?)
    """, [segment, segment, channel, channel])
