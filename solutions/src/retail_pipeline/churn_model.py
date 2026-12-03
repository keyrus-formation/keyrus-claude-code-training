"""Churn model (data-science track, case study 4.2).

A customer is *active* at a reference date if they placed at least one non-cancelled
order in the 180 days before it. An active customer *churns* if they place no
non-cancelled order in the 90 days after it.

Features use only orders strictly before the reference date (no leakage). The model is
validated over time: trained at one date, tested at a later one, as it would be used.

    python -m retail_pipeline.churn_model                 # train, evaluate, score
    python -m retail_pipeline.churn_model --score-date 2026-08-24
"""

from __future__ import annotations

import argparse
import logging
from datetime import date, timedelta
from pathlib import Path

import duckdb
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .config import ROOT, WAREHOUSE_PATH

log = logging.getLogger(__name__)

FEATURES = ["recency_days", "orders_90d", "orders_prev_90d", "orders_365d",
            "tenure_days", "is_vip", "is_b2b"]
HORIZON_DAYS = 90

QUERY = """
with o as (
    select customer_id, cast(order_ts as date) as d
    from staging.stg_orders
    where status <> 'cancelled' and cast(order_ts as date) < date '{as_of}'
),
future as (
    select distinct customer_id
    from staging.stg_orders
    where status <> 'cancelled'
      and cast(order_ts as date) >= date '{as_of}'
      and cast(order_ts as date) <  date '{as_of}' + interval {horizon} day
),
cust as (select customer_id, segment, signup_date from staging.stg_customers)
select
    o.customer_id,
    date_diff('day', max(o.d), date '{as_of}')                                    as recency_days,
    count(*) filter (where o.d >= date '{as_of}' - interval 90 day)              as orders_90d,
    count(*) filter (where o.d >= date '{as_of}' - interval 180 day
                       and o.d <  date '{as_of}' - interval 90 day)  as orders_prev_90d,
    count(*) filter (where o.d >= date '{as_of}' - interval 365 day)             as orders_365d,
    date_diff('day', any_value(c.signup_date), date '{as_of}')                   as tenure_days,
    (any_value(c.segment) = 'VIP')::int                                           as is_vip,
    (any_value(c.segment) = 'B2B')::int                                           as is_b2b,
    (f.customer_id is null)::int                                                  as churned
from o
join cust c using (customer_id)
left join future f using (customer_id)
group by o.customer_id, f.customer_id
having max(o.d) >= date '{as_of}' - interval 180 day
order by o.customer_id
"""


def build_dataset(con: duckdb.DuckDBPyConnection, as_of: date) -> pd.DataFrame:
    """One row per customer active at `as_of`, with features and the churn label."""
    return con.sql(QUERY.format(as_of=as_of.isoformat(), horizon=HORIZON_DAYS)).df()


def train(train_df: pd.DataFrame):
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    return model.fit(train_df[FEATURES], train_df["churned"])


def evaluate(model, test_df: pd.DataFrame) -> dict[str, float]:
    """Test AUC of the model, and of a recency-only baseline."""
    scores = model.predict_proba(test_df[FEATURES])[:, 1]
    return {
        "auc_model": roc_auc_score(test_df["churned"], scores),
        "auc_recency_baseline": roc_auc_score(test_df["churned"], test_df["recency_days"]),
        "churn_rate": float(test_df["churned"].mean()),
        "customers": float(len(test_df)),
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--train-date", type=date.fromisoformat, default=date(2025, 12, 1))
    ap.add_argument("--test-date", type=date.fromisoformat, default=date(2026, 3, 1))
    ap.add_argument("--score-date", type=date.fromisoformat, default=date(2026, 8, 24))
    ap.add_argument("--out", type=Path, default=ROOT / "exports" / "churn_scores.csv")
    a = ap.parse_args()

    con = duckdb.connect(str(WAREHOUSE_PATH), read_only=True)
    model = train(build_dataset(con, a.train_date))
    metrics = evaluate(model, build_dataset(con, a.test_date))
    log.info("Test at %s: %s", a.test_date, {k: round(v, 3) for k, v in metrics.items()})

    # Final model refit on the latest date whose 90-day outcome is known, then score today.
    model = train(build_dataset(con, a.score_date - timedelta(days=HORIZON_DAYS)))
    current = build_dataset(con, a.score_date)
    current["churn_score"] = model.predict_proba(current[FEATURES])[:, 1].round(4)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    # No personal data in the export: customer_id and score only.
    current[["customer_id", "churn_score"]].sort_values("churn_score", ascending=False) \
        .to_csv(a.out, index=False)
    log.info("%d active customers scored -> %s", len(current), a.out)


if __name__ == "__main__":
    main()
