# Legacy churn score — written in 2024 by a data scientist who has since left. Never reviewed.
# "AUC 1.0, ready for production" says the handover email.
# Material for HD1 prompts, HD2 exploration and optimisation, HD3 debugging: slow, leaky, and its 2 tests never look at how the label is built.
import sys

import duckdb
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split


def features(db):
    con = duckdb.connect(db, read_only=True)
    o = con.sql("select * from staging.stg_orders").df()
    c = con.sql("select * from staging.stg_customers").df()
    rows = []
    for i, cust in c.iterrows():
        mine = o[o["customer_id"] == cust["customer_id"]]
        if len(mine) == 0:
            continue
        last = mine["order_ts"].max()
        rows.append({
            "customer_id": cust["customer_id"],
            "n_orders": len(mine),
            "n_cancelled": (mine["status"] == "cancelled").sum(),
            "total": mine["total_amount"].sum(),
            "days_since_last": (pd.Timestamp("2026-09-01") - last).days,
            "vip": 1 if cust["segment"] == "VIP" else 0,
            # churned = no order in the last 90 days
            "churned": 1 if (pd.Timestamp("2026-09-01") - last).days > 90 else 0,
        })
    return pd.DataFrame(rows)


def main(db):
    df = features(db)
    X = df.drop(columns=["customer_id", "churned"])
    y = df["churned"]
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.3)
    m = RandomForestClassifier(n_estimators=200)
    m.fit(X_train, y_train)
    print("AUC", roc_auc_score(y_test, m.predict_proba(X_test)[:, 1]))
    df["score"] = m.predict_proba(X)[:, 1]
    df.to_csv("churn_scores.csv", index=False)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/retail.duckdb")
