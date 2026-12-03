from pathlib import Path

import duckdb
from streamlit.testing.v1 import AppTest

# solutions/app/dashboard.py here; app/dashboard.py once both are copied into the project
APP = Path(__file__).resolve().parents[1] / "app" / "dashboard.py"


def make_db(path, with_mart=False):
    c = duckdb.connect(str(path))
    c.sql("create schema staging")
    c.sql("""create table staging.stg_customers as select * from (values
        ('C1', 'VIP'), ('C2', 'B2C')) t(customer_id, segment)""")
    c.sql("""create table staging.stg_orders as select * from (values
        ('O1', 'C1', timestamp '2026-01-05 10:00', 'web',   'delivered', 'EUR', 100.00),
        ('O2', 'C2', timestamp '2026-01-06 10:00', 'store', 'delivered', 'USD', 100.00),
        ('O3', 'C2', timestamp '2026-02-06 10:00', 'web',   'cancelled', 'EUR', 999.00),
        ('O4', 'C1', timestamp '2031-01-01 00:00', 'web',   'delivered', 'EUR', 999.00)
        ) t(order_id, customer_id, order_ts, channel, status, currency, total_amount)""")
    if with_mart:
        c.sql("create schema marts")
        c.sql("""create table marts.mart_customers_at_risk as select * from (values
            ('C1', 'a@x.com', 'VIP', 70, 500.0, true)) t(customer_id, email, segment,
            days_since_last_order, revenue_last_12m, is_at_risk)""")
    c.close()


def run(tmp_path, monkeypatch, **kw):
    db = tmp_path / "w.duckdb"
    make_db(db, **kw)
    monkeypatch.setenv("DUCKDB_PATH", str(db))
    at = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not at.exception
    return at


def test_kpis_exclude_cancelled_and_future_and_convert_fx(tmp_path, monkeypatch):
    at = run(tmp_path, monkeypatch)
    kpis = {m.label: m.value for m in at.metric}
    assert kpis["Revenue (EUR)"] == "192"                  # 100 EUR + 100 USD x 0.92
    assert kpis["Orders"] == "2"


def test_segment_filter(tmp_path, monkeypatch):
    at = run(tmp_path, monkeypatch)
    at.sidebar.multiselect[0].select("VIP").run()
    assert {m.label: m.value for m in at.metric}["Revenue (EUR)"] == "100"


def test_at_risk_table_has_no_email(tmp_path, monkeypatch):
    at = run(tmp_path, monkeypatch, with_mart=True)
    assert len(at.dataframe) == 1
    assert {m.label: m.value for m in at.metric}["Customers at risk"] == "1"
    assert "email" not in at.dataframe[0].value.columns


def test_without_mart_the_page_says_so(tmp_path, monkeypatch):
    at = run(tmp_path, monkeypatch)
    assert len(at.dataframe) == 0
    assert "mart_customers_at_risk" in at.caption[0].value
