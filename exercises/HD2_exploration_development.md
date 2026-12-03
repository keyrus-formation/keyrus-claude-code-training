# HD2 — Understanding an existing codebase and producing Data code

Start from your HD1 branch (or from the `state-hd2` branch). Remember to `/clear` between exercises.

---

## Exercise 2.1 — Map RetailCo (35 min)

Goal: produce `docs/ARCHITECTURE.md`, understandable in 5 minutes by a newcomer.

Expected content:
1. a **Mermaid** diagram of the flow: raw CSVs → Python pipeline → DuckDB/Snowflake → staging models → marts;
2. a table of dbt models: name, grain, materialisation, tests;
3. Python dependencies declared vs actually imported;
4. the lineage of `fct_orders` (use `dbt ls --select +fct_orders`);
5. a **"Risk areas"** section (at least 3, with file and line) and an **"Open questions for the business"** section.

Constraint: stay in Plan Mode or `default` mode during exploration; only allow the file `docs/ARCHITECTURE.md` to be written.
Verification: tick in the document every claim that **you** have verified yourself. How many did you find to be inaccurate?

🚀 Going further: ask Claude to use subagents in parallel (one for `src/`, one for `dbt_project/`) and compare the consumption (`/usage`).

---

## Exercise 2.2 — Migrate a Snowflake query to a dbt model (50 min, pairs)

The query [`sql/legacy/customer_ltv.sql`](../sql/legacy/customer_ltv.sql) runs every night on Snowflake. It must become the model `dbt_project/models/marts/dim_customers.sql`.

1. **Explore (Plan Mode)**: have Claude list all the problems of the query (performance, correctness, portability). Add what you had noted yourselves.
2. **Plan**: grain, reused models, columns, tests. Validate the plan as a pair.
3. **Implement**: portable DuckDB/Snowflake SQL (project macros), YAML with description and tests.
4. **Verify**: `cd dbt_project && DBT_PROFILES_DIR=. dbt build --select +dim_customers`.
5. **Compare**: for 5 customers, compare your figures with those of the old logic (run on DuckDB). **Explain every discrepancy** in the model description.

Question to ask yourselves at the end: is your full `dbt build` entirely green?

🚀 Going further: make `fct_orders` incremental (`materialized='incremental'`, `unique_key='order_id'`, `merge` strategy on Snowflake), filtered on `updated_at`.

---

## Exercise 2.3 — Pick a track (35 min)

Same skills in every track (plan, generate, check against a reference); pick the one closest to your job. You keep the same track in Exercise 3.2 (tests) and in the Half-day 4 case study.

| Track | You build | Extra install |
| --- | --- | --- |
| **A. Data engineering** | A fast, identical rewrite of the legacy report | none |
| **B. Data science** | Churn features, a label and a baseline | `pip install -e ".[ds]"` (scikit-learn) |
| **C. Front-end app** | A Streamlit sales dashboard | `pip install -e ".[app]"` (Streamlit) |

Already done if you installed with `pip install -e ".[dev,app,ds]"` as in the README. Otherwise, run it in the activated virtual environment.

### Track A — Optimise the legacy report

[`src/retail_pipeline/legacy_report.py`](../src/retail_pipeline/legacy_report.py) computes monthly revenue by category. It takes about 90 seconds.

Goal: a new module `src/retail_pipeline/monthly_report.py`, under one second, **strictly identical result**.

Required method (give it to Claude):
1. run the old report **only once** and save its output as the reference (`tests/fixtures/monthly_report_reference.csv`);
2. diagnose the causes of slowness;
3. rewrite (vectorised pandas or DuckDB), with typing and docstrings;
4. write a test that compares the new output with the reference;
5. measure the gain.

Underlying question: does the old report make a questionable business choice on orders that appear several times? Should it be reproduced or fixed? Who decides?

### Track B — Churn features and a baseline

The question from sales: *which active customers will stop buying?* Here you build the dataset and a first baseline. The model itself comes in the case study.

Definitions (give them to Claude as they are):
- reference date `as_of` = 2025-12-01;
- a customer is **active** if they placed at least one non-cancelled order in the 180 days before `as_of`;
- an active customer has **churned** (label = 1) if they place no non-cancelled order in the 90 days after `as_of`;
- features use **only orders before `as_of`**: days since last order, orders in the last 90 days, orders in the 90 days before that, orders in the last 365 days, tenure (days since signup), segment.

Ready-made prompt (start in Plan Mode, `Shift+Tab`):

```text
Read staging.stg_orders and staging.stg_customers in data/retail.duckdb (read only).
Write src/retail_pipeline/churn_features.py with a function build_dataset(con, as_of)
that returns one row per active customer, with the features and the churn label defined
below. Then compute the AUC of a recency-only baseline (days since last order) with
scikit-learn's roc_auc_score.
<paste the four definitions above>
Write a pytest test proving there is no leakage: adding an order after as_of must not
change any feature, only the label. Use a tiny in-memory DuckDB fixture, not the warehouse.
```

What a good result looks like (check yours against it):

| Check | Expected at 2025-12-01 |
| --- | --- |
| Active customers | 1,546 |
| Churn rate | 33.1% |
| Recency-only baseline AUC | 0.64 |
| Leakage test | passes; it fails if a feature uses `<=` instead of `<` on `as_of` |

Traps worth discussing: if a feature forgets the `< as_of` filter, the 2031 anomaly orders give some customers a negative recency; reading `data/raw/customers.csv` instead of `stg_customers` brings back the 40 duplicated customers, and their orders count twice; a random train/test split would mix past and future, so in the case study you validate over time.

### Track C — A sales dashboard

Sales leadership wants one page: revenue, orders, average basket, monthly revenue, filters by segment and channel.

Ready-made prompt (start in Plan Mode):

```text
Write a Streamlit app app/dashboard.py on the local warehouse data/retail.duckdb.
Open it read-only; the path comes from the env variable DUCKDB_PATH, default
data/retail.duckdb. Use staging.stg_orders joined to staging.stg_customers (segment).
Revenue = non-cancelled orders, converted to EUR with FX_TO_EUR from
src/retail_pipeline/config.py (amount x rate), future-dated orders excluded.
Show 3 KPIs (revenue EUR, orders, average basket), a monthly revenue bar chart,
and sidebar filters by segment and channel. No customer names or emails on screen.
```

Run it: `streamlit run app/dashboard.py`. It opens in your browser at http://localhost:8501.

What a good result looks like, with no filter:

| KPI | Expected |
| --- | --- |
| Revenue (EUR) | 5,737,254 |
| Orders | 18,095 |
| Average basket (EUR) | 317.06 |

If you get **6,632,374** and **20,878** orders, the app reads `marts.fct_orders`: you have just found the Half-day 3 fan-out bug. Note it and keep it for Half-day 3. Other traps: dividing by the FX rate instead of multiplying, and the CHF/USD orders left unconverted.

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
