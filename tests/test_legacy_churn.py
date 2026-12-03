"""Existing tests of the legacy churn score: they pass… and yet its AUC 1.0 is pure leakage.

Lesson of HD3: a green suite only proves what it tests. Nothing here checks how the label is built.
"""

import duckdb

from retail_pipeline.legacy_churn import features


def make_db(path):
    c = duckdb.connect(str(path))
    c.sql("create schema staging")
    c.sql("""create table staging.stg_customers as select * from (values
        ('C1', 'VIP'), ('C2', 'B2C'), ('C3', 'B2C')) t(customer_id, segment)""")
    c.sql("""create table staging.stg_orders as select * from (values
        ('C1', timestamp '2026-08-01 10:00', 'delivered', 100.0),
        ('C1', timestamp '2026-07-01 10:00', 'cancelled',  50.0),
        ('C2', timestamp '2026-01-01 10:00', 'delivered', 200.0)
        ) t(customer_id, order_ts, status, total_amount)""")
    c.close()


def test_one_row_per_customer_with_orders(tmp_path):
    make_db(tmp_path / "w.duckdb")
    df = features(str(tmp_path / "w.duckdb"))
    assert sorted(df["customer_id"]) == ["C1", "C2"]          # C3 has no order


def test_churn_label_is_binary(tmp_path):
    make_db(tmp_path / "w.duckdb")
    df = features(str(tmp_path / "w.duckdb")).set_index("customer_id")
    assert set(df["churned"]) <= {0, 1}
    assert df.loc["C2", "churned"] == 1                         # no order in the last 90 days
