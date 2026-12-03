# RetailCo — data pipeline (Python + dbt, DuckDB in dev / Snowflake in test)

Keyrus training project. Fictional sales data of a retailer (customers, orders, payments, products).

## Commands
- Install: `pip install -e ".[dev,app,ds]"`
- Python tests: `pytest -q` — lint: `ruff check src tests`
- Reload the local warehouse: `python scripts/generate_data.py && python -m retail_pipeline.pipeline`
- dbt: `cd dbt_project && DBT_PROFILES_DIR=. dbt build --select <model>+` (DuckDB target by default)
- Snowflake: add `--target snowflake`, **only after explicit approval**

## Architecture
- `src/retail_pipeline/`: extract (raw CSV, all text) → transform → quality → load (DuckDB/Snowflake)
- `dbt_project/models/staging` (views: typing + deduplication) → `marts` (tables: business logic)
- The "official" transformations live in dbt; Python is for ingestion and checks.
- Front-end: Streamlit sales dashboard `app/dashboard.py`, reads `data/retail.duckdb` read-only (path from env `DUCKDB_PATH`), staging and marts only.
- Data science: churn model `src/retail_pipeline/churn_model.py` (scikit-learn), features from `staging` strictly before the reference date, validated over time.
- `app/` and `churn_model.py` are built during the training (half-days 2 to 4); they may not exist yet.

## Business pitfalls (IMPORTANT)
- Source amounts come in two formats: `1234.50` and French `1 234,50` (space = thousands separator).
- `orders.csv` holds several versions of the same order (change data capture): keep the latest (`updated_at` max).
- An order can have 2 payments (card + voucher): aggregate `payments` by `order_id` before any join.
- Orders are in EUR, USD or CHF. `FX_TO_EUR[currency]` = value of one unit in EUR: amount_eur = amount × rate.
- Future dates and negative amounts exist in the source: flag them, never delete them silently.

## Conventions
- Every bug fix = a regression test that fails before the fix.
- dbt models: grain in the description, `unique` + `not_null` on the key, portable SQL via `macros/`.
- Python: type hints, docstrings, no `iterrows`, `logging` rather than `print`.
- Commits: `type(scope): message` (feat, fix, refactor, test, docs).

## Security
- Never read `.env` or display credentials. Never modify `data/raw/`.
- Show only aggregates, or at most 20 rows of customer data.

## Compaction
On /compact, keep: modified files, test commands and their last result, decisions taken.
