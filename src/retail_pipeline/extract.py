"""Extraction: reads the raw files dropped by the source systems."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .config import RAW_DIR

SOURCES = ["customers", "orders", "order_lines", "payments", "products"]


def read_source(name: str, raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Reads a source file as raw text (no typing at this stage)."""
    if name not in SOURCES:
        raise ValueError(f"Unknown source: {name!r}. Expected: {SOURCES}")
    path = raw_dir / f"{name}.csv"
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def read_all(raw_dir: Path = RAW_DIR) -> dict[str, pd.DataFrame]:
    return {name: read_source(name, raw_dir) for name in SOURCES}
