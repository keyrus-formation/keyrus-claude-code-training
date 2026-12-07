"""Build the finished RetailCo warehouse for the showcase, apart from the participants' one.

    python -m showcase.build          # or let `streamlit run showcase/app.py` do it on first launch

Raw CSVs -> showcase/.build/retailco.duckdb (never data/retail.duckdb), then dbt build with the
solution models (fixed fct_orders, mart_customers_at_risk), then the solution churn model's scores
in marts.churn_scores. The shipped code and dbt_project/ are not modified: dbt runs on a copy.
"""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import duckdb

from retail_pipeline import extract, load

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "showcase" / ".build"
DB = BUILD / "retailco.duckdb"
API = "http://127.0.0.1:8765"  # where showcase/app.py serves the solution API
SCORE_DATE = date(2026, 9, 1)  # the case study's reference date


def solution_module(name: str):
    """Import solutions/src/retail_pipeline/<name>.py as retail_pipeline.<name> (it imports .config)."""
    path = ROOT / "solutions" / "src" / "retail_pipeline" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"retail_pipeline.{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build() -> Path:
    if BUILD.exists():
        shutil.rmtree(BUILD)
    project = BUILD / "dbt_project"
    shutil.copytree(ROOT / "dbt_project", project,
                    ignore=shutil.ignore_patterns("target", "logs", "dbt_packages", ".user.yml"))
    shutil.copytree(ROOT / "solutions" / "dbt_project", project, dirs_exist_ok=True)

    load.load_to_duckdb(extract.read_all(), db_path=DB)

    dbt = shutil.which("dbt", path=str(Path(sys.executable).parent)) or "dbt"
    run = subprocess.run(
        [dbt, "build", "--project-dir", str(project), "--profiles-dir", str(project)],
        env={**os.environ, "DUCKDB_PATH": str(DB), "DBT_TARGET": "dev"},
        capture_output=True, text=True)
    if run.returncode != 0:
        raise RuntimeError("dbt build failed:\n" + run.stdout[-3000:])

    cm = solution_module("churn_model")
    con = duckdb.connect(str(DB))
    try:
        test = cm.evaluate(cm.train(cm.build_dataset(con, date(2025, 12, 1))),
                           cm.build_dataset(con, date(2026, 3, 1)))
        model = cm.train(cm.build_dataset(con, SCORE_DATE - timedelta(days=cm.HORIZON_DAYS)))
        scores = cm.build_dataset(con, SCORE_DATE)
        scores["churn_score"] = model.predict_proba(scores[cm.FEATURES])[:, 1].round(4)
        scores = scores[["customer_id", "churn_score"]]  # no personal data
        con.sql("create or replace table marts.churn_scores as select * from scores")
        con.execute("create or replace table marts.churn_model_metrics as select ? as auc_model, "
                    "? as auc_recency_baseline", [test["auc_model"], test["auc_recency_baseline"]])
    finally:
        con.close()
    return DB


if __name__ == "__main__":
    print(build())
