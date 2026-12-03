from datetime import date

import duckdb
import numpy as np
import pandas as pd
import pytest

from retail_pipeline.churn_model import FEATURES, build_dataset, evaluate, train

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


def test_cancelled_orders_are_not_activity(con):
    before = build_dataset(con, AS_OF).set_index("customer_id")
    con.sql("insert into staging.stg_orders "
            "values ('C1', timestamp '2026-02-25 10:00', 'cancelled')")
    after = build_dataset(con, AS_OF).set_index("customer_id")
    assert after.loc["C1", "orders_90d"] == before.loc["C1", "orders_90d"]
    assert after.loc["C1", "recency_days"] == 9               # still the 2026-02-20 order


def test_segment_flags_and_tenure(con):
    df = build_dataset(con, AS_OF).set_index("customer_id")
    assert df.loc["C2", ["is_vip", "is_b2b"]].tolist() == [0, 0]
    assert df.loc["C1", "tenure_days"] == (AS_OF - date(2024, 1, 1)).days


def test_evaluate_reports_the_model_next_to_a_baseline():
    rng = np.random.default_rng(0)
    n = 400
    recency = rng.integers(0, 180, n)
    df = pd.DataFrame({f: rng.integers(0, 5, n) for f in FEATURES})
    df["recency_days"] = recency
    df["churned"] = (recency + rng.normal(0, 40, n) > 90).astype(int)
    metrics = evaluate(train(df.iloc[:300]), df.iloc[300:])
    assert set(metrics) == {"auc_model", "auc_recency_baseline", "churn_rate", "customers"}
    assert metrics["customers"] == 100
    assert 0.5 < metrics["auc_recency_baseline"] < 1.0         # informative, not leaked


def test_fixed_seed_gives_the_same_scores():
    rng = np.random.default_rng(1)
    df = pd.DataFrame({f: rng.integers(0, 5, 200) for f in FEATURES})
    df["churned"] = rng.integers(0, 2, 200)
    a = train(df).predict_proba(df[FEATURES])[:, 1]
    b = train(df).predict_proba(df[FEATURES])[:, 1]
    assert np.allclose(a, b)
