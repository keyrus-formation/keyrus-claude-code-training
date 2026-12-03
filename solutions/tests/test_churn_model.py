from datetime import date

import duckdb
import pytest

from retail_pipeline.churn_model import FEATURES, build_dataset

AS_OF = date(2026, 3, 1)


@pytest.fixture
def con():
    c = duckdb.connect()
    c.sql("create schema staging")
    c.sql("""create table staging.stg_customers as select * from (values
        ('C1', 'VIP', date '2024-01-01'),
        ('C2', 'B2C', date '2024-01-01'),
        ('C3', 'B2B', date '2024-01-01')) t(customer_id, segment, signup_date)""")
    c.sql("""create table staging.stg_orders as select * from (values
        ('C1', timestamp '2026-02-20 10:00', 'delivered'),
        ('C1', timestamp '2026-04-01 10:00', 'delivered'),   -- after AS_OF: C1 stays
        ('C2', timestamp '2026-01-10 10:00', 'delivered'),
        ('C2', timestamp '2026-04-01 10:00', 'cancelled'),   -- cancelled: C2 churns
        ('C3', timestamp '2025-01-10 10:00', 'delivered')    -- inactive for > 180 days
        ) t(customer_id, order_ts, status)""")
    return c


def test_label_and_active_population(con):
    df = build_dataset(con, AS_OF).set_index("customer_id")
    assert set(df.index) == {"C1", "C2"}                   # C3 not active at AS_OF
    assert df.loc["C1", "churned"] == 0
    assert df.loc["C2", "churned"] == 1
    assert df.loc["C1", "recency_days"] == 9
    assert df.loc["C1", "is_vip"] == 1


def test_no_leakage_from_orders_after_as_of(con):
    before = build_dataset(con, AS_OF).set_index("customer_id")[FEATURES]
    con.sql("insert into staging.stg_orders "
            "values ('C2', timestamp '2026-03-05 10:00', 'delivered')")
    after = build_dataset(con, AS_OF).set_index("customer_id")
    assert after[FEATURES].equals(before)                  # features unchanged
    assert after.loc["C2", "churned"] == 0                 # only the label sees the future
