# HD2 — Code exploration and AI-assisted development

Start from your HD1 branch (or from the `state-hd2` branch). Remember to `/clear` between exercises.

RetailCo has three parts, and today you explore and extend all three: the **data pipeline and dbt** (data engineering), the **API and a web dashboard** (backend + front-end), and the **churn score** (data science). Each exercise ends with a solution: try first, then open it.

| Exercise | Topic | Time |
| --- | --- | --- |
| 2.1 Map RetailCo (pipeline, API, churn score) | all three | 25 min |
| 2.2 Migrate a Snowflake query to a dbt model | data engineering | 35 min |
| 2.3 A sales dashboard, checked against the API | backend + front-end | 30 min |
| 2.4 Churn: the dataset, a baseline, and the legacy "AUC 1.0" | data science | 30 min |
| Bonus A / B: optimise the legacy report / the legacy churn features | data engineering / data science | fast finishers |

Prerequisite: `pip install -e ".[dev,app,ds,api]"`, as in the README (Streamlit, scikit-learn and FastAPI included).

---

## Exercise 2.1 — Map RetailCo (25 min) · common

Goal: produce `docs/ARCHITECTURE.md`, understandable in 5 minutes by a newcomer, covering the three parts of the project.

Ready-made prompt (Plan Mode first, `Shift+Tab`):

```text
Explore this repository without modifying anything, then write docs/ARCHITECTURE.md with:
1. a Mermaid diagram of the flow: raw CSVs -> Python pipeline -> DuckDB -> dbt staging -> marts,
   plus the API (src/retail_pipeline/api.py) and the legacy churn score
   (src/retail_pipeline/legacy_churn.py), each linked to the tables it reads;
2. a table of the dbt models: name, grain, materialisation, tests;
3. a table of the API routes: method and path, parameters, table read, SQL (file:line), what it returns;
4. a "Legacy churn score" section: population, label, features, how it is evaluated, what it writes;
5. the Python dependencies declared in pyproject.toml (with their extras) vs actually imported in src/;
6. the lineage of fct_orders (run: cd dbt_project && DBT_PROFILES_DIR=. dbt ls --select +fct_orders);
7. a "Risk areas" section with at least one risk per part (pipeline/dbt, API, churn score), each
   with file and line, and an "Open questions for the business" section.
Read the code; do not run legacy_churn.py (it writes churn_scores.csv). Only write docs/ARCHITECTURE.md.
```

Verification: pick **three** claims, **one per part**, and check them yourself (open the file, run the command, call the route at http://127.0.0.1:8000/docs). Tick the ones that are right. How many were wrong?

<details>
<summary><b>Solution — explained</b></summary>

**1. Flow.** A good diagram looks like this:

```mermaid
flowchart LR
    CSV["data/raw/*.csv<br>customers, orders, order_lines, payments, products"] --> PY["src/retail_pipeline<br>extract → transform → quality → load"]
    PY --> RAW[("DuckDB data/retail.duckdb<br>schema raw")]
    RAW --> STG["dbt staging (views)<br>stg_orders, stg_customers, stg_payments"]
    STG --> MART["dbt marts (tables)<br>fct_orders"]
    MART --> API["API (FastAPI) api.py<br>/orders, /kpis"]
    STG --> API
    API --> CRM["CRM, sales dashboard"]
    STG --> CHURN["legacy_churn.py<br>RandomForest"]
    CHURN --> CSVOUT["churn_scores.csv"]
```

**2. dbt models.**

| Model | Grain | Materialisation | Tests |
| --- | --- | --- | --- |
| `stg_orders` | one row per order, latest version (`updated_at` max) | view | `unique` + `not_null` on `order_id`, `accepted_values` on `status` |
| `stg_customers` | one row per customer | view | `unique` + `not_null` on `customer_id` |
| `stg_payments` | one row per payment | view | `unique` + `not_null` on `payment_id`, `relationships` `order_id` → `stg_orders` |
| `fct_orders` | *meant to be* one row per order | table | `unique` + `not_null` on `order_id` — **`unique` fails** |

**3. API routes** (`src/retail_pipeline/api.py`; FastAPI also serves `/docs` and `/openapi.json`):

| Route | Parameters | Reads | SQL | Returns |
| --- | --- | --- | --- | --- |
| `GET /health` | none | nothing | none | `{"status": "ok"}` |
| `GET /orders/{order_id}` | `order_id` (path) | `marts.fct_orders` | line 49, parameterised (`?`), `fetchone()` | the order with `paid_amount` and `is_fully_paid`; 404 if unknown |
| `GET /customers/{customer_id}` | `customer_id` (path) | `staging.stg_customers` | line 58, `select *`, parameterised | every column, **including `first_name`, `last_name`, `email`** |
| `GET /kpis` | `segment`, `channel` (query, optional) | `marts.fct_orders` joined to `staging.stg_customers` | lines 67–79; the parameters are pasted into the SQL with f-strings at **lines 69 and 71** | `revenue`, `orders`, `average_basket` |

**4. Legacy churn score** (`src/retail_pipeline/legacy_churn.py`):
- **Population**: every customer with at least one order in `stg_orders`, of any status and any date (1,893 customers).
- **Reference date**: fixed, 2026-09-01 (lines 28 and 31).
- **Features**: `n_orders`, `n_cancelled`, `total` (in the order's currency, cancelled orders included), `days_since_last`, `vip`.
- **Label**: `churned = 1` if `days_since_last > 90` (line 31). It is computed from a feature: see Exercise 2.4.
- **Evaluation**: random `train_test_split` 70/30 (line 40), `RandomForestClassifier(n_estimators=200)` without `random_state` (line 41), AUC printed (line 43).
- **Output**: `churn_scores.csv` in the current folder, a score for every customer, training rows included (lines 44–45).

**5. Dependencies.** Declared: `pandas`, `duckdb`, plus the extras `dev` (pytest, ruff, dbt-duckdb), `app` (streamlit), `ds` (scikit-learn), `api` (fastapi, uvicorn, httpx) and `snowflake`. Imported in `src/`: `pandas`, `duckdb`; `fastapi` in `api.py`; `sklearn` in `legacy_churn.py`; `snowflake.connector` only inside `load_to_snowflake` (`load.py`, line 36). Nothing is imported without being declared, but `api.py` needs the `api` extra and `legacy_churn.py` the `ds` extra: a plain `pip install -e .` cannot run them.

**6. Lineage of `fct_orders`.** `dbt ls --select +fct_orders` lists the sources `raw.orders` and `raw.payments`, the models `stg_orders` and `stg_payments`, `fct_orders` itself, and their tests.

**7. Risk areas** (all planted; they are the material of half-days 3 and 4):

| Part | File and line | Risk |
| --- | --- | --- |
| dbt | `dbt_project/models/marts/fct_orders.sql:22` | `left join` on `payments`: an order with 2 payments gives 2 rows (fan-out, 2,796 extra rows) |
| pipeline | `src/retail_pipeline/transform.py:23` | `parse_amount` replaces the comma but not the space: `'1 234,50'` becomes `None` |
| pipeline | `src/retail_pipeline/transform.py:45` | ascending sort + `keep="first"` keeps the **oldest** version of an order |
| pipeline | `src/retail_pipeline/transform.py:49` | divides by the FX rate instead of multiplying |
| pipeline | `src/retail_pipeline/legacy_report.py:11` | `iterrows()` over ~50,000 lines: very slow |
| API | `src/retail_pipeline/api.py:69`, `:71` | request values pasted into SQL: **SQL injection** (`segment=x' or '1'='1` returns every order) |
| API | `src/retail_pipeline/api.py:58` | `select *` on customers: name and email leave the API (personal data) |
| API | `src/retail_pipeline/api.py:76` | `/kpis` reads `fct_orders` (fan-out), keeps cancelled and future orders, does not convert currencies |
| churn | `src/retail_pipeline/legacy_churn.py:28`, `:31` | the label is a threshold on a feature (`days_since_last > 90`): **leakage**, hence "AUC 1.0" |
| churn | `src/retail_pipeline/legacy_churn.py:40` | random split, no time split; no seed (line 41) |

**Open questions for the business:** which version of an order is authoritative? Do returned orders count as revenue? What should happen to future-dated orders and negative amounts? Are the FX rates fixed or daily? Who may see customer names through the API? What does "churned" mean for the retention team, and over which horizon?

**Typical inaccuracies to catch:** "`fct_orders` has one row per order" (the YAML says so, the data does not); "amounts are parsed correctly" (only the simple format is); "`/kpis` returns revenue in EUR" (the docstring says "sales KPIs", the SQL sums mixed currencies); "the churn model has an AUC of 1.0" (it says so, it measures nothing); invented line numbers. That is the point of ticking claims: **Claude describes what the code says it does, not what it does**.

</details>

---

## Exercise 2.2 — Migrate a Snowflake query to a dbt model (35 min, pairs) · data engineering

The query [`sql/legacy/customer_ltv.sql`](../sql/legacy/customer_ltv.sql) runs every night on Snowflake. It computes each customer's lifetime value (LTV). It must become the model `dbt_project/models/marts/dim_customers.sql`.

Ready-made prompt (Plan Mode):

```text
Read sql/legacy/customer_ltv.sql. List every problem you see: performance, correctness,
portability. Then plan its migration to a dbt model dbt_project/models/marts/dim_customers.sql:
one row per customer, built on ref() models only (no raw tables), portable across DuckDB and
Snowflake (use the macros in dbt_project/macros and dbt's cross-database macros), with a YAML
entry that states the grain and tests customer_id (unique, not_null).
In the model description, list every intended difference from the legacy query.
Then implement it and run: cd dbt_project && DBT_PROFILES_DIR=. dbt build --select +dim_customers
```

Then pick 5 customers and compare their `order_count` and `total_revenue` with what the old logic would give. **Explain every difference.**

<details>
<summary><b>Solution — explained</b></summary>

**Problems in the legacy query** (a good list has all six):

| Line | Problem | Kind |
| --- | --- | --- |
| 10–21 | five correlated subqueries on the same table, one per column | performance |
| 10 | `order_count` counts cancelled orders, `total_revenue` (line 14) excludes them | correctness |
| 15–18 | `total_paid` reads `raw.orders`, which holds several versions of an order: payments are counted once per version | correctness |
| 11 | `REPLACE(',', '.')` turns `1 234,50` into `1 234.50`, which `TRY_TO_NUMBER` cannot read: the amount is lost | correctness |
| 23 | `segment IN ('B2C', 'B2B', 'VIP')` filters nothing: these are all the segments | dead code |
| 20 | `DATEDIFF(...)`, `TRY_TO_NUMBER` are Snowflake-only | portability |

**The model** (full file: `solutions/dbt_project/models/marts/dim_customers.sql`):

```sql
with customers as (select * from {{ ref('stg_customers') }}),
orders as (select * from {{ ref('fct_orders') }} where status <> 'cancelled'),
customer_orders as (
    select customer_id, count(*) as order_count, sum(total_amount) as total_revenue,
           sum(paid_amount) as total_paid, max(order_ts) as last_order_ts
    from orders group by customer_id
)
select c.customer_id, upper(c.first_name) || ' ' || upper(c.last_name) as customer_name,
       c.segment, c.city,
       coalesce(o.order_count, 0) as order_count, coalesce(o.total_revenue, 0) as total_revenue,
       coalesce(o.total_paid, 0) as total_paid, o.last_order_ts,
       {{ dbt.datediff('o.last_order_ts', 'current_date', 'day') }} as days_since_last_order
from customers c left join customer_orders o on o.customer_id = c.customer_id
```

Why it is better: one pass over the orders instead of five; `stg_orders` already keeps only the latest version and parses both amount formats (macro `parse_amount`); `dbt.datediff` compiles on both DuckDB and Snowflake.

**Explaining the differences** for your 5 customers — each gap comes from one of these, and the model description must say so:
- `order_count` is **lower**: cancelled orders are no longer counted;
- `total_revenue` is **higher** for customers with French-format amounts above 1,000: they are no longer lost;
- `total_paid` is **lower** for customers with updated orders: no more counting per version.

**The trap:** `dim_customers` is built on `fct_orders`, which still has the fan-out bug. Is your full `dbt build` green? **No**: `unique_fct_orders_order_id` still fails, and `total_paid` is inflated for customers with split payments. That is fixed in half-day 3 (Exercise 3.1); after the fix, `dim_customers` is right without any change.

</details>

---

## Exercise 2.3 — A sales dashboard, checked against the API (30 min) · backend + front-end

Sales leadership wants one web page: revenue, orders, average basket, monthly revenue, with filters by customer segment and sales channel. You build it with **Streamlit**, a Python library that turns a script into a web page. Then you compare it with what the RetailCo **API** already serves to the CRM: in Exercise 1.1 you noted that `GET /kpis` returns **€7.2 M**.

**Step 1 — the dashboard (20 min).** Ready-made prompt (Plan Mode first):

```text
Write a Streamlit app app/dashboard.py on the local warehouse data/retail.duckdb.
Open it read-only; the path comes from the env variable DUCKDB_PATH, default
data/retail.duckdb. Use staging.stg_orders joined to staging.stg_customers (segment).
Revenue = non-cancelled orders, converted to EUR with FX_TO_EUR from
src/retail_pipeline/config.py (amount x rate), future-dated orders excluded.
Show 3 KPIs (revenue EUR, orders, average basket), a monthly revenue bar chart,
and sidebar filters by segment and channel. No customer names or emails on screen.
```

Run it: `streamlit run app/dashboard.py`. It opens in your browser at http://localhost:8501. Stop it with `Ctrl+C`.

Check, with no filter: **Revenue 5,737,254 EUR · Orders 18,095 · Average basket 317.06 EUR**.

**Step 2 — the API disagrees (10 min).** Same KPIs, two answers. Ready-made prompt (`/clear` first):

```text
The RetailCo API (src/retail_pipeline/api.py) and app/dashboard.py both give revenue, orders and
average basket, with different figures. Call GET /kpis with no filter through
fastapi.testclient.TestClient on retail_pipeline.api:app (it reads data/retail.duckdb).
Explain the gap step by step, one difference at a time: for each step give the line of api.py
responsible and prove it with a read-only query on data/retail.duckdb that returns revenue and
orders after that step. Modify neither file. Write the result as a table in docs/BACKLOG.md
under the heading "API /kpis: to fix in half-day 3".
```

<details>
<summary><b>Solution — explained</b></summary>

**Step 1.** Full file: `solutions/app/dashboard.py`. The core is one SQL query and three lines of filters:

```python
DB_PATH = os.getenv("DUCKDB_PATH", str(WAREHOUSE_PATH))
FX_SQL = "case currency " + " ".join(f"when '{c}' then {r}" for c, r in FX_TO_EUR.items()) + " end"

con = duckdb.connect(DB_PATH, read_only=True)
orders = con.sql(f"""
    select o.order_id, cast(date_trunc('month', o.order_ts) as date) as month, o.channel,
           c.segment, o.total_amount * {FX_SQL} as amount_eur
    from staging.stg_orders o
    left join staging.stg_customers c using (customer_id)
    where o.status <> 'cancelled' and o.order_ts <= current_timestamp
""").df()

segments = st.sidebar.multiselect("Segment", sorted(orders["segment"].dropna().unique()))
if segments:
    orders = orders[orders["segment"].isin(segments)]
```

Then `st.metric` for the three KPIs and `st.bar_chart(orders.groupby("month")["amount_eur"].sum())`.

Why each choice:
- **`stg_orders`**, not `fct_orders`: staging has one row per order; `fct_orders` still has the fan-out bug;
- **FX from `config.py`**, not typed in the app: one source of truth for the rates;
- **`read_only=True`**: a dashboard must never be able to change the warehouse;
- **`DUCKDB_PATH`**: lets the tests (Exercise 3.2) point the app to a small test database.

**If your figures differ**, the gap tells you the bug:

| You see | Cause |
| --- | --- |
| 6,632,374 EUR, 20,878 orders | the app reads `marts.fct_orders`: fan-out (fixed in 3.1) |
| 5,785,943 EUR | FX rate divided instead of multiplied |
| 5,758,767 EUR | no FX conversion at all |

**Step 2.** `GET /kpis` returns `{"revenue": 7227658.5, "orders": 22796, "average_basket": 320.29}`. The gap of **€1,490,404** breaks down into four causes, all in the query of `api.py` (lines 72–79):

| Step | Line of `api.py` | Revenue | Orders |
| --- | --- | --- | --- |
| `/kpis` as shipped | | 7,227,658.50 | 22,796 |
| read `stg_orders` instead of `fct_orders` (fan-out: 2,796 duplicate rows) | 76 | 6,326,247.88 | 20,000 |
| leave out the 1,829 cancelled orders | 67 (no status filter) | 5,780,910.02 | 18,171 |
| leave out the 76 future-dated orders (2031 anomalies) | 67 (no date filter) | 5,758,766.62 | 18,095 |
| convert USD and CHF to EUR (`amount × FX_TO_EUR`) | 73 | **5,737,254.16** | **18,095** |

The last line is the dashboard. Average basket: 320.29 → 317.06.

A good answer also notices, without being asked, that `segment` and `channel` are pasted into the SQL with f-strings (lines 69 and 71): `?segment=x' or '1'='1` returns all 22,796 orders. That is not a figure problem, it is a **security** problem; it goes in the backlog too.

What to take away:
- **two front doors, one definition**: the business rule "revenue = non-cancelled, in EUR, no future orders" must live in one place (dbt, or a shared function), not be rewritten in each app;
- **a dashboard is checked against a figure you trust**, and so is an API: "it returns JSON" proves nothing;
- the backlog you just wrote is the starting point of Exercise 3.2 (test the API, fix it test-first).

</details>

---

## Exercise 2.4 — Churn: the dataset, a baseline, and the legacy "AUC 1.0" (30 min) · data science

Sales asks: *which active customers will stop buying?* A data scientist who has left wrote a score, `src/retail_pipeline/legacy_churn.py`, announced as "AUC 1.0, ready for production". Today you build an honest dataset and a simple baseline, then find out what the 1.0 really measures. The model itself comes in Exercise 3.3.

Definitions (they are in the prompt):
- reference date `as_of` = 2025-12-01;
- a customer is **active** if they placed at least one non-cancelled order in the 180 days before `as_of`;
- an active customer has **churned** (label = 1) if they place no non-cancelled order in the 90 days after `as_of`;
- features use **only orders before `as_of`**.

**Step 1 — the dataset and a baseline (20 min).** Ready-made prompt (Plan Mode first):

```text
Write src/retail_pipeline/churn_model.py with a function build_dataset(con, as_of) that reads
staging.stg_orders and staging.stg_customers from a DuckDB connection and returns one row per
active customer, sorted by customer_id, with:
- features computed only from non-cancelled orders strictly before as_of: recency_days (days
  since last order), orders_90d, orders_prev_90d (90 to 180 days before), orders_365d,
  tenure_days (days since signup), is_vip, is_b2b;
- label churned = 1 if the customer has no non-cancelled order in [as_of, as_of + 90 days).
A customer is active if their last non-cancelled order is within 180 days before as_of.
Then, in a short script, open data/retail.duckdb read-only, build the dataset at 2025-12-01 and
print: number of customers, churn rate, and the AUC of a recency-only baseline
(sklearn.metrics.roc_auc_score(churned, recency_days)).
```

Check: **1,546 active customers · churn rate 33.1% · baseline AUC 0.64**.

**Step 2 — why does the legacy score say 1.0? (10 min).** Ready-made prompt (`/clear` first):

```text
Read src/retail_pipeline/legacy_churn.py. Do not run main(): it writes churn_scores.csv.
Call its features() function on data/retail.duckdb and print: number of customers, churn rate,
how many days_since_last are negative, and roc_auc_score(churned, days_since_last).
Then compare it with build_dataset in src/retail_pipeline/churn_model.py: population, reference
date, how the label is built, which data the features may see, how it is validated.
Explain, citing file:line, why it reports an AUC of 1.0 while our baseline gives 0.64.
Modify nothing.
```

<details>
<summary><b>Solution — explained</b></summary>

**Step 1.** Full file: `solutions/src/retail_pipeline/churn_model.py` (function `build_dataset`; the rest of the file is for Exercise 3.3 and the case study). The whole dataset is one SQL query:

```sql
with o as (                         -- past orders only: this is what prevents leakage
    select customer_id, cast(order_ts as date) as d from staging.stg_orders
    where status <> 'cancelled' and cast(order_ts as date) < date '{as_of}'
),
future as (                         -- who orders in the 90 days after as_of: the label
    select distinct customer_id from staging.stg_orders
    where status <> 'cancelled' and cast(order_ts as date) >= date '{as_of}'
      and cast(order_ts as date) < date '{as_of}' + interval 90 day
)
select o.customer_id,
       date_diff('day', max(o.d), date '{as_of}')                       as recency_days,
       count(*) filter (where o.d >= date '{as_of}' - interval 90 day)  as orders_90d,
       ...                                                              -- same pattern for the other counts
       (f.customer_id is null)::int                                     as churned
from o join staging.stg_customers c using (customer_id)
left join future f using (customer_id)
group by o.customer_id, f.customer_id
having max(o.d) >= date '{as_of}' - interval 180 day                  -- active customers only
order by o.customer_id
```

How to read the results:
- **33.1% churn**: one active customer in three stops buying within 90 days. A model that always says "no churn" is right 67% of the time, which is why we measure with **AUC** instead of accuracy.
- **AUC** = the probability that a random churner gets a higher score than a random non-churner. 0.5 = coin toss, 1.0 = perfect. **Recency alone gives 0.64**: customers who have not ordered for a while are more likely to leave. The model in 3.3 must beat that.

Traps:
- forgetting `< as_of` on the features: the 2031 anomaly orders give some customers a **negative** recency, and the features see the future;
- reading `data/raw/customers.csv` instead of `stg_customers`: its 40 duplicated customers make their orders count twice;
- counting cancelled orders as activity.

**Step 2.** `features()` returns **1,893 customers, 42.7% "churned", 83 negative `days_since_last`**, and `roc_auc_score(churned, days_since_last)` = **1.0** with no model at all.

| | Legacy score (`legacy_churn.py`) | `build_dataset` |
| --- | --- | --- |
| Population | every customer who ever ordered (1,893), even long gone | active customers only (1,546) |
| Reference date | 2026-09-01, the same for features and label | `as_of`; features before it, label after it |
| Label | `days_since_last > 90` (line 31): a fact about the **past** | no order in the **next** 90 days |
| Features | all orders, cancelled ones included (line 25–26), future-dated ones too (83 negative recencies) | non-cancelled orders strictly before `as_of` |
| Validation | random `train_test_split` (line 40), no seed (line 41) | a later date (Exercise 3.3) |
| AUC | 1.0 | 0.64 (baseline), 0.72 for the model in 3.3 |

Why 1.0: the label is a threshold on the feature `days_since_last` (line 28 computes it, line 31 builds the label from the same number). The forest only has to learn "> 90"; it predicts nothing about the future. That is **label leakage**. Rule of thumb, also in `.claude/rules/ml.md`: an AUC above 0.9 on churn is an alarm, not a success.

What to tell the business: the legacy score is not "ready for production"; it ranks customers by how long ago they last ordered, which a one-line query does better. The honest figure is 0.64 for that rule, and a real model (3.3) reaches 0.72.

</details>

---

## 🚀 Bonus A — Optimise the legacy report · data engineering

For those who finish early. [`src/retail_pipeline/legacy_report.py`](../src/retail_pipeline/legacy_report.py) computes monthly revenue by category in about 90 seconds. Goal: a new module `src/retail_pipeline/monthly_report.py`, under one second, **strictly identical result**.

Method to give Claude: run the old report **once** and save its output as the reference (`tests/fixtures/monthly_report_reference.csv`); diagnose the slowness; rewrite (vectorised pandas or DuckDB); write a test comparing with the reference; measure the gain.

<details>
<summary><b>Solution — explained</b></summary>

Full file: `solutions/src/retail_pipeline/monthly_report.py`. Why the old code is slow: `iterrows()` over ~50,000 order lines, and for each one a full scan of the orders and of the products (`iloc[0]` on a filter). The rewrite is one DuckDB query: join lines, orders and products once, `group by` month and category. Result: about **0.2 s instead of ~90 s, 84 rows, zero difference**.

The subtle point: the old code takes the **first occurrence** of a duplicated order in the file (`iloc[0]`), not the latest version. To stay identical, the rewrite does the same on purpose (`row_number() over (partition by order_id order by file_row) = 1`). A "cleaner" version that keeps the latest version gives different figures. The right move: reproduce first, then propose the fix to the business, and say so.

</details>

---

## 🚀 Bonus B — Optimise the legacy churn features · data science

[`src/retail_pipeline/legacy_churn.py`](../src/retail_pipeline/legacy_churn.py), function `features()`, loops over the 2,000 customers with `iterrows()` and filters the 20,000 orders for each one. Goal: a function `features_fast(db)` in a new file `src/retail_pipeline/legacy_churn_fast.py` that returns **exactly the same table**, much faster. Same method as Bonus A: freeze the old output first, then rewrite, then prove.

```text
In a new file src/retail_pipeline/legacy_churn_fast.py, write features_fast(db) that returns
exactly the same DataFrame as features() in src/retail_pipeline/legacy_churn.py, without iterrows
(one groupby, or one DuckDB query). Keep its behaviour, flaws included: we optimise, we do not fix.
Prove it: compare both outputs column by column after sorting by customer_id, and time both.
Do not modify legacy_churn.py and do not run its main().
```

<details>
<summary><b>Solution — explained</b></summary>

One `groupby` replaces the loop:

```python
def features_fast(db):
    con = duckdb.connect(db, read_only=True)
    o = con.sql("select * from staging.stg_orders").df()
    c = con.sql("select * from staging.stg_customers").df()
    g = o.assign(canc=o["status"].eq("cancelled")).groupby("customer_id").agg(
        n_orders=("order_id", "size"), n_cancelled=("canc", "sum"),
        total=("total_amount", "sum"), last=("order_ts", "max"))
    out = c[["customer_id", "segment"]].merge(g, left_on="customer_id", right_index=True)
    days = (pd.Timestamp("2026-09-01") - out["last"]).dt.days
    return pd.DataFrame({
        "customer_id": out["customer_id"], "n_orders": out["n_orders"],
        "n_cancelled": out["n_cancelled"], "total": out["total"], "days_since_last": days,
        "vip": (out["segment"] == "VIP").astype(int), "churned": (days > 90).astype(int),
    }).reset_index(drop=True)
```

Measured on the training warehouse: **about 3 s → 0.1 s, 1,893 rows, all seven columns identical**. The inner `merge` drops customers without orders, exactly as the `continue` of the loop does.

The subtle point is the same as Bonus A: it is tempting to "fix while we are here" (leave out cancelled orders, cut at a reference date). That would change the scores without anyone deciding it. An optimisation keeps the behaviour; the fix is a separate, announced change (the new model of Exercise 3.3).

</details>

---

## Quiz — Half-day 2 (8 questions, 6 min)

[Quiz — Half-day 2 (Excel, sheet "Half-day 2")](../questionnaire/quizzes.xlsx)

[Answers, with explanations (Excel, sheet "Half-day 2")](../solutions/quiz-answers.xlsx)
