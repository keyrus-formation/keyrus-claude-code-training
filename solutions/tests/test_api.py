"""API tests on a tiny fixture warehouse (Exercise 3.2)."""

import duckdb
import pytest
from fastapi.testclient import TestClient

from retail_pipeline.api import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    db = tmp_path / "w.duckdb"
    c = duckdb.connect(str(db))
    c.sql("create schema staging")
    c.sql("create schema marts")
    c.sql("""create table staging.stg_customers as select * from (values
        ('C1', 'Ana', 'Silva', 'ana@x.com', 'Lyon', 'VIP', date '2024-01-01'),
        ('C2', 'Ben', 'Ross',  'ben@x.com', 'Nice', 'B2C', date '2024-02-01')
        ) t(customer_id, first_name, last_name, email, city, segment, signup_date)""")
    c.sql("""create table staging.stg_orders as select * from (values
        ('O1', 'C1', timestamp '2026-01-05 10:00', 'web',   'delivered', 'EUR', 100.00),
        ('O2', 'C2', timestamp '2026-01-06 10:00', 'store', 'delivered', 'USD', 100.00),
        ('O3', 'C2', timestamp '2026-02-06 10:00', 'web',   'cancelled', 'EUR', 999.00),
        ('O4', 'C1', timestamp '2031-01-01 00:00', 'web',   'delivered', 'EUR', 999.00)
        ) t(order_id, customer_id, order_ts, channel, status, currency, total_amount)""")
    c.sql("""create table marts.fct_orders as select * from (values
        ('O1', 'C1', 100.00, 100.00, true)) t(order_id, customer_id, total_amount, paid_amount,
        is_fully_paid)""")
    c.sql("""create table marts.mart_customers_at_risk as select * from (values
        ('C1', 'ana@x.com', 'VIP', 70, 3, 500.0, true),
        ('C2', 'ben@x.com', 'B2C', 95, 1, 800.0, true),
        ('C3', 'cy@x.com',  'B2C', 10, 9, 900.0, false)
        ) t(customer_id, email, segment, days_since_last_order, orders_last_12m, revenue_last_12m,
            is_at_risk)""")
    c.close()
    monkeypatch.setenv("DUCKDB_PATH", str(db))
    return TestClient(app)


def test_kpis_exclude_cancelled_and_future_and_convert_fx(client):
    assert client.get("/kpis").json() == {"revenue": 192.0, "orders": 2, "average_basket": 96.0}


def test_kpis_segment_filter(client):
    assert client.get("/kpis", params={"segment": "VIP"}).json()["revenue"] == 100.0


def test_kpis_filter_is_not_injectable(client):
    r = client.get("/kpis", params={"segment": "x' or '1'='1"})
    assert r.status_code == 200
    assert r.json()["orders"] == 0


def test_customer_has_no_personal_data(client):
    body = client.get("/customers/C1").json()
    assert body["segment"] == "VIP"
    assert not {"first_name", "last_name", "email"} & body.keys()


def test_unknown_order_is_404(client):
    assert client.get("/orders/NOPE").status_code == 404


def test_at_risk_lists_only_at_risk_customers_without_email(client):
    body = client.get("/customers/at-risk").json()
    assert [r["customer_id"] for r in body] == ["C2", "C1"]      # highest revenue first
    assert all("email" not in r for r in body)


def test_at_risk_segment_filter(client):
    assert [r["customer_id"] for r in client.get("/customers/at-risk",
                                                 params={"segment": "VIP"}).json()] == ["C1"]


def test_at_risk_filter_is_not_injectable(client):
    assert client.get("/customers/at-risk", params={"segment": "x' or '1'='1"}).json() == []


def test_at_risk_route_is_not_shadowed(client):
    r = client.get("/customers/at-risk")
    assert r.status_code == 200 and isinstance(r.json(), list)
