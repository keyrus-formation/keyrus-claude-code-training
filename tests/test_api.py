"""Existing API tests: they pass… and yet /kpis is wrong and injectable (see HD3)."""

import duckdb
from fastapi.testclient import TestClient

from retail_pipeline.api import app


def test_health():
    assert TestClient(app).get("/health").json() == {"status": "ok"}


def test_kpis_returns_the_three_figures(tmp_path, monkeypatch):
    db = tmp_path / "w.duckdb"
    c = duckdb.connect(str(db))
    c.sql("create schema staging")
    c.sql("create schema marts")
    c.sql("""create table staging.stg_customers as select * from (values
        ('C1', 'VIP')) t(customer_id, segment)""")
    c.sql("""create table marts.fct_orders as select * from (values
        ('O1', 'C1', 'web', 100.0)) t(order_id, customer_id, channel, total_amount)""")
    c.close()
    monkeypatch.setenv("DUCKDB_PATH", str(db))
    body = TestClient(app).get("/kpis").json()
    assert set(body) == {"revenue", "orders", "average_basket"}
