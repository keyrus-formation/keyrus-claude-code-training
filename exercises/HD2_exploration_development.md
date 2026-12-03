# HD2 — Understanding an existing codebase and producing Data code

Start from your HD1 branch (or from the `state-hd2` branch). Remember to `/clear` between exercises.

Today everyone builds three kinds of output on the same RetailCo data: a **dbt model** (data engineering), a **web dashboard** (front-end) and the **first half of a churn model** (data science). Each exercise ends with a solution: try first, then open it.

Prerequisite: `pip install -e ".[dev,app,ds]"`, as in the README (Streamlit and scikit-learn included).

---

## Exercise 2.1 — Map RetailCo (25 min) · common

Goal: produce `docs/ARCHITECTURE.md`, understandable in 5 minutes by a newcomer.

Ready-made prompt (Plan Mode first, `Shift+Tab`):

```text
Explore this repository without modifying anything, then write docs/ARCHITECTURE.md with:
1. a Mermaid diagram of the flow: raw CSVs -> Python pipeline -> DuckDB -> dbt staging -> marts;
2. a table of the dbt models: name, grain, materialisation, tests;
3. the Python dependencies declared in pyproject.toml vs actually imported in src/;
4. the lineage of fct_orders (run: cd dbt_project && DBT_PROFILES_DIR=. dbt ls --select +fct_orders);
5. a "Risk areas" section (at least 3, each with file and line) and an
   "Open questions for the business" section.
Only write docs/ARCHITECTURE.md.
```

Verification: pick **three** claims in the document and check them yourself (open the file, run the command). Tick the ones that are right. How many were wrong?

<details>
<summary><b>Solution — explained</b></summary>

**1. Flow.** A good diagram looks like this:

```mermaid
flowchart LR
    CSV["data/raw/*.csv<br>customers, orders, order_lines, payments, products"] --> PY["src/retail_pipeline<br>extract → transform → quality → load"]
    PY --> RAW[("DuckDB data/retail.duckdb<br>schema raw")]
    RAW --> STG["dbt staging (views)<br>stg_orders, stg_customers, stg_payments"]
    STG --> MART["dbt marts (tables)<br>fct_orders"]
```

**2. dbt models.**

| Model | Grain | Materialisation | Tests |
| --- | --- | --- | --- |
| `stg_orders` | one row per order, latest version (`updated_at` max) | view | `unique` + `not_null` on `order_id`, `accepted_values` on `status` |
| `stg_customers` | one row per customer | view | `unique` + `not_null` on `customer_id` |
| `stg_payments` | one row per payment | view | `unique` + `not_null` on `payment_id`, `relationships` `order_id` → `stg_orders` |
| `fct_orders` | *meant to be* one row per order | table | `unique` + `not_null` on `order_id` — **`unique` fails** |

**3. Dependencies.** Declared: `pandas`, `duckdb` (plus the `dev`, `app`, `ds` and `snowflake` extras). Imported in `src/`: `pandas`, `duckdb`, and `snowflake.connector` only inside `load_to_snowflake` (`load.py`, line 36), so the Snowflake extra is needed only for that target. Nothing is imported without being declared.

**4. Lineage of `fct_orders`.** `dbt ls --select +fct_orders` lists the sources `raw.orders` and `raw.payments`, the models `stg_orders` and `stg_payments`, `fct_orders` itself, and their tests.

**5. Risk areas** (the four planted bugs of half-day 3, plus the legacy report):

| File and line | Risk |
| --- | --- |
| `dbt_project/models/marts/fct_orders.sql:22` | `left join` on `payments`: an order with 2 payments gives 2 rows (fan-out) |
| `src/retail_pipeline/transform.py:23` | `parse_amount` replaces the comma but not the space: `'1 234,50'` becomes `None` |
| `src/retail_pipeline/transform.py:45` | ascending sort + `keep="first"` keeps the **oldest** version of an order |
| `src/retail_pipeline/transform.py:49` | divides by the FX rate instead of multiplying |
| `src/retail_pipeline/legacy_report.py:11` | `iterrows()` over ~50,000 lines: very slow |

**Open questions for the business:** which version of an order is authoritative? Do returned orders count as revenue? What should happen to future-dated orders and negative amounts? Are the FX rates fixed or daily?

**Typical inaccuracies to catch:** "`fct_orders` has one row per order" (the YAML says so, the data does not); "amounts are parsed correctly" (only the simple format is); invented line numbers. That is the point of ticking claims: **Claude describes what the code says it does, not what it does**.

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

## Exercise 2.3 — A sales dashboard (30 min) · front-end

Sales leadership wants one web page: revenue, orders, average basket, monthly revenue, with filters by customer segment and sales channel. You build it with **Streamlit**, a Python library that turns a script into a web page.

Ready-made prompt (Plan Mode first):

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

<details>
<summary><b>Solution — explained</b></summary>

Full file: `solutions/app/dashboard.py`. The core is one SQL query and three lines of filters:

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

</details>

---

## Exercise 2.4 — Churn: the dataset and a baseline (30 min) · data science

Sales asks: *which active customers will stop buying?* Today you build the dataset a model learns from, and a simple baseline to beat. The model itself comes in Exercise 3.3.

Definitions (they are in the prompt):
- reference date `as_of` = 2025-12-01;
- a customer is **active** if they placed at least one non-cancelled order in the 180 days before `as_of`;
- an active customer has **churned** (label = 1) if they place no non-cancelled order in the 90 days after `as_of`;
- features use **only orders before `as_of`**.

Ready-made prompt (Plan Mode first):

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

<details>
<summary><b>Solution — explained</b></summary>

Full file: `solutions/src/retail_pipeline/churn_model.py` (function `build_dataset`; the rest of the file is for Exercise 3.3 and the case study). The whole dataset is one SQL query:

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

</details>

---

## 🚀 Bonus — Optimise the legacy report · data engineering

For those who finish early. [`src/retail_pipeline/legacy_report.py`](../src/retail_pipeline/legacy_report.py) computes monthly revenue by category in about 90 seconds. Goal: a new module `src/retail_pipeline/monthly_report.py`, under one second, **strictly identical result**.

Method to give Claude: run the old report **once** and save its output as the reference (`tests/fixtures/monthly_report_reference.csv`); diagnose the slowness; rewrite (vectorised pandas or DuckDB); write a test comparing with the reference; measure the gain.

<details>
<summary><b>Solution — explained</b></summary>

Full file: `solutions/src/retail_pipeline/monthly_report.py`. Why the old code is slow: `iterrows()` over ~50,000 order lines, and for each one a full scan of the orders and of the products (`iloc[0]` on a filter). The rewrite is one DuckDB query: join lines, orders and products once, `group by` month and category. Result: about **0.2 s instead of ~90 s, 84 rows, zero difference**.

The subtle point: the old code takes the **first occurrence** of a duplicated order in the file (`iloc[0]`), not the latest version. To stay identical, the rewrite does the same on purpose (`row_number() over (partition by order_id order by file_row) = 1`). A "cleaner" version that keeps the latest version gives different figures. The right move: reproduce first, then propose the fix to the business, and say so.

</details>

---

## Quiz — Half-day 2 (8 questions, 6 min)

One answer per question. The trainer gives the answers at the end.

1. You must replace every call to a deprecated function, but you don't know which files use it. What is the most efficient approach in Claude Code?
   A) `Glob` with the function name as the pattern.
   B) Write new versions of all source files.
   C) `Glob` to list the files, then `Edit` each one.
   D) `Grep` to find every file and line containing the call, then `Edit` each match.

2. You need to rename the column `cust_id` to `customer_id` in one SQL file, where it appears 14 times. Which tool usage is most efficient?
   A) A `sed` command across the whole repository.
   B) One `Edit` call with `old_string: "cust_id"`, `new_string: "customer_id"` and `replace_all: true`.
   C) Read the file and `Write` the whole file back with the changes.
   D) 14 separate `Edit` calls, each with enough context to be unique.

3. Claude's `Edit` fails with "old_string is not unique in the file" when changing one of three identical `coalesce(amount, 0)` lines. What is the right recovery?
   A) Retry `Edit` with a longer `old_string`, including surrounding lines, so it matches exactly one place.
   B) Use `replace_all`, which changes all three lines.
   C) Use `replace_all`, then revert the two unwanted changes with further edits.
   D) Delete the file and recreate it from memory.

4. Mapping a client's dbt project with 400 models, the main session's context fills up with SQL and its answers degrade. What should you do?
   A) Paste the whole repository into the prompt at once.
   B) Delegate the exploration to subagents that return concise findings.
   C) Ask the main session to forget the older files.
   D) Keep exploring in the main session, reading only the first 50 lines of each file.

5. During a long mapping session (like Exercise 2.1), earlier findings get lost when Claude Code compacts the context. What practice prevents this?
   A) Ask Claude to remember the findings.
   B) Disable compaction for exploration sessions.
   C) Restart the session every 30 minutes.
   D) Have Claude write key findings to a file (e.g. a draft `docs/ARCHITECTURE.md`) and re-read it when needed.

6. Monthly revenue in a client dashboard dropped 15% last month, and nobody knows why. How should the investigation with Claude be decomposed?
   A) Adaptively: start with broad exploration, then create new sub-tasks from what the findings reveal.
   B) One subagent per database table, then merge the results.
   C) A fixed list of 20 sub-tasks covering every plausible cause, executed in order.
   D) Ask for a single final answer with no intermediate steps.

7. Claude writes a new dbt model, then reviews it in the same conversation. The review rarely finds the problems a colleague finds later. How should the review be set up?
   A) A fresh, independent instance (e.g. the `data-reviewer` subagent) that sees only the model and the review criteria.
   B) Ask the same conversation to review it critically, "as if someone else wrote it".
   C) Use a higher temperature for the review.
   D) Have the same conversation review it twice.

8. The legacy report gives €1.23M of revenue for March, the new dbt mart €1.31M. How should your summary for the client present this?
   A) Report only the newest figure.
   B) Report the average (€1.27M) as the best estimate.
   C) Present both, each with its source and definition, and explain the likely gap.
   D) Leave the figure out, since the sources disagree.
