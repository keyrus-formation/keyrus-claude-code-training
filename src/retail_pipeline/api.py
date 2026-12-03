"""RetailCo API: read-only HTTP access to the warehouse, used by the CRM and the sales dashboard.

    uvicorn retail_pipeline.api:app --reload        # then open http://127.0.0.1:8000/docs

Reads the local DuckDB warehouse read-only (env DUCKDB_PATH, default data/retail.duckdb).

TRAINER NOTE: this module contains deliberate flaws (HD3 bug hunt and API tests, HD4 security
review). Do not fix them before the session.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from typing import Annotated

import duckdb
from fastapi import Depends, FastAPI, HTTPException

from .config import WAREHOUSE_PATH

app = FastAPI(title="RetailCo API", version="0.1.0")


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
    """One order with the amount paid."""
    order = _one(con, "select * from marts.fct_orders where order_id = ?", [order_id])
    if order is None:
        raise HTTPException(404, "order not found")
    return order


@app.get("/customers/{customer_id}")
def get_customer(customer_id: str, con: Con) -> dict:
    """Customer profile for the CRM."""
    customer = _one(con, "select * from staging.stg_customers where customer_id = ?", [customer_id])
    if customer is None:
        raise HTTPException(404, "customer not found")
    return customer


@app.get("/kpis")
def kpis(con: Con, segment: str | None = None, channel: str | None = None) -> dict:
    """Sales KPIs, optionally filtered by customer segment and sales channel."""
    where = "where 1 = 1"
    if segment:
        where += f" and c.segment = '{segment}'"
    if channel:
        where += f" and o.channel = '{channel}'"
    return _one(con, f"""
        select round(sum(o.total_amount), 2)::double as revenue,
               count(*)                           as orders,
               round(avg(o.total_amount), 2)::double as average_basket
        from marts.fct_orders o
        join staging.stg_customers c using (customer_id)
        {where}
    """)
