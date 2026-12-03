"""Transformations: cleaning and typing of the raw data (fixed version)."""

from __future__ import annotations

import re

import pandas as pd

from .config import FX_TO_EUR

_SPACES = re.compile(r"[\s  ]")  # space, no-break space, narrow no-break space


def parse_amount(value: str | None) -> float | None:
    """Converts a text amount to a float.

    Accepts '1234.50' and the French format '1 234,50' (spaces or no-break
    spaces as thousands separators). Returns None if empty or unreadable.
    """
    if value is None:
        return None
    cleaned = _SPACES.sub("", str(value)).replace(",", ".")
    if cleaned == "":
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def clean_customers(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["email"] = out["email"].str.strip().str.lower().replace("", None)
    out["city"] = out["city"].replace("", None)
    out["signup_date"] = pd.to_datetime(out["signup_date"]).dt.date
    out = out.drop_duplicates()
    return out.reset_index(drop=True)


def clean_orders(df: pd.DataFrame) -> pd.DataFrame:
    """Cleans the orders and keeps only the latest version of each order."""
    out = df.copy()
    out["order_ts"] = pd.to_datetime(out["order_ts"])
    out["updated_at"] = pd.to_datetime(out["updated_at"])
    out["total_amount"] = out["total_amount"].map(parse_amount).astype("Float64")

    # Fix 1: keep the MOST RECENT version of each order
    out = out.sort_values("updated_at").drop_duplicates("order_id", keep="last")

    # Fix 2: FX_TO_EUR = value of one unit of currency in EUR → multiply (vectorised)
    out["total_amount_eur"] = out["total_amount"] * out["currency"].map(FX_TO_EUR)
    return out.reset_index(drop=True)


def clean_payments(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["amount"] = out["amount"].astype(float)
    out["paid_at"] = pd.to_datetime(out["paid_at"])
    return out


def build_order_facts(orders: pd.DataFrame, payments: pd.DataFrame) -> pd.DataFrame:
    """One row per order, with the total amount paid."""
    # Fix 3: aggregate payments to the order grain BEFORE the join (fan-out)
    paid = (
        payments.groupby("order_id", as_index=False)["amount"].sum()
        .rename(columns={"amount": "paid_amount"})
    )
    facts = orders.merge(paid, on="order_id", how="left", validate="one_to_one")
    facts["paid_amount"] = facts["paid_amount"].fillna(0.0)
    facts["is_fully_paid"] = facts["paid_amount"].round(2) >= facts["total_amount"].round(2)
    return facts
