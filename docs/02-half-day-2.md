# Half-day 2 — Understanding an existing codebase and producing Data code

**Themes covered**: 3. Code understanding and exploration · 4. AI-assisted Data development
**Participant exercises**: [`exercises/HD2_exploration_development.md`](../exercises/HD2_exploration_development.md)

> The session start time is up to the organiser (e.g. 09:00 or 13:30). All timings below are offsets from the start of the session (0:00 to 4:00).

| Offset | Duration | Sequence | Format |
| --- | --- | --- | --- |
| 0:00 | 10 min | Back to HD1: a `CLAUDE.md` shown on screen | Discussion |
| 0:10 | 25 min | 3.1 Explore an unfamiliar repository | Talk + demo |
| 0:35 | 25 min | **Exercise 2.1** — Map RetailCo · common | Individual practice |
| 1:00 | 15 min | 3.2 Document the existing code | Demo |
| 1:15 | 30 min | 4.1 Generate and modify SQL / Python / dbt | Talk + demo |
| 1:45 | 15 min | Break | |
| 2:00 | 35 min | **Exercise 2.2** — Migrate a Snowflake query to a dbt model · data engineering | Pairs |
| 2:35 | 10 min | 4.2 Optimise existing code | Talk |
| 2:45 | 30 min | **Exercise 2.3** — A sales dashboard (Streamlit) · front-end | Individual |
| 3:15 | 30 min | **Exercise 2.4** — Churn: the dataset and a baseline · data science | Individual |
| 3:45 | 15 min | Quiz, wrap-up and HD3 preparation | Individual + discussion |

---

## 0:00 — Back to HD1 (10 min)

Display a volunteer's `CLAUDE.md` and compare it with the model solution. Question to the room: "which business pitfalls did `/init` miss?"
Expected answer: the amount format, multiple versions of orders, split payments. They will come back later.

---

## 0:10 — 3.1 Explore an unfamiliar repository (25 min)

### Key messages

Typical consultant situation: you arrive on an engagement, facing a repository with 300 dbt models and 40 Python scripts, no up-to-date documentation, and 2 days to become operational.
Claude Code is particularly strong here: it reads fast, cross-references files and answers precise questions.

Funnel approach:

1. **Overview**: "explain the architecture of this repository: layers, data flows, technologies, entry points".
2. **Data flow**: "trace the path of an order from the raw CSV to `fct_orders`, file by file".
3. **Dependencies**: "which Python dependencies are actually imported? which are declared but unused?", "which dbt models depend on `stg_orders`?".
4. **Targeted questions**: "where are currencies handled?", "what happens if an amount is empty?".
5. **Risk areas**: "which parts of the code look fragile or inconsistent to you? cite the lines".

Good practices:
- stay in Plan Mode or `default` mode: we explore, we do not modify anything;
- **ask for files and line numbers to be cited**, and check 1 or 2 claims yourself: Claude can be wrong on a detail;
- for a large repository, ask for an exploration subagent ("use subagents to explore the staging and marts folders in parallel"): the detail of the reads stays out of the main conversation, only the summary comes back;
- rely on native tools: `dbt ls --select +fct_orders`, `dbt docs generate` (`manifest.json` contains the full lineage), `git log --stat` to see what changes.

### Demo (10 min, two prompts, read-only)

First prompt (5 min): follow one real order end to end.

```text
Follow order O009237 from data/raw/orders.csv to fct_orders. At each step show its row(s),
the SQL lines responsible (file:line) and prove it with a query. Modify nothing.
```

Expected answer:

| Step | What Claude should show | Where |
| --- | --- | --- |
| `raw.orders` | 2 rows: `delivered` (updated 2026-02-17), then `returned` (updated 2026-03-02); amount `'1 339,50'` as text | `data/raw/orders.csv` |
| `stg_orders` | 1 row: `returned`, 1339.50 | latest `updated_at` kept by the `qualify` at `stg_orders.sql:22`; amount parsed by `parse_amount` at `stg_orders.sql:14` |
| `fct_orders` | 1 row: `paid_amount` 1339.50, `is_fully_paid` true | payments join at `fct_orders.sql:22` |

Point out that every step comes with its query: that is "cite **and check**". Two of the pitfalls `/init` missed (order versions, amount format) show on one real order, and keeping the *first* row of the file, as the legacy report does, would say `delivered`: wrong. Don't trace the whole lineage here; that is item 4 of Exercise 2.1.

Then (5 min):

```text
Ignore the git history: it tracks the training material, not this project. From reading the code alone,
what are the 3 riskiest areas? Cite file:line. Modify nothing.
```

Depending on the run, Claude often spots the join on payments or the deduplication. **Do not validate or correct anything now**: "we note it, and come back to it in HD3".

---

## 0:35 — Exercise 2.1: map RetailCo (25 min)

Deliverable: a `docs/ARCHITECTURE.md` file generated with Claude, containing a Mermaid diagram of the flow, the list of models and their grains, the dependencies, and an "open questions" section.
Success criterion: a newcomer understands the project after 5 minutes of reading, and **every claim has been verified** (ticked in the document).

---

## 1:00 — 3.2 Document the existing code (15 min)

Three levels of documentation, from most to least durable:

| Level | Example | Typical prompt |
| --- | --- | --- |
| In the code | Docstrings, comments on business rules | "add docstrings to the public functions of `transform.py`, without changing the code" |
| In dbt | Model and column `description` in the YAML files | "complete the descriptions in `_staging.yml` from the SQL; flag what you cannot infer" |
| In the repository | `ARCHITECTURE.md`, `README` | (exercise 2.1) |

Key message: **generated documentation describes what the code does, not what it should do**. If the code is wrong (as it is here), the documentation will faithfully describe the bug.
Always ask for an "assumptions and points to validate with the business" section.

---

## 1:15 — 4.1 Generate and modify SQL, Python and dbt (30 min)

### Key messages

- **Give the dialect and the target**: "Snowflake SQL", "compatible with DuckDB and Snowflake via the project macros".
- **Give the grain** before any query: "one row per customer and per month".
- **Give the real names**: let Claude read the existing models rather than describing columns from memory.
- **Require verification**: "compile with `dbt compile`, then `dbt build --select model+` and fix until everything passes".
- **Small steps**: staging first, then mart; one model at a time.

Snowflake specifics to remind people of (and to put in `CLAUDE.md` at the client):

| Topic | What to specify in the prompt |
| --- | --- |
| Deduplication | `QUALIFY ROW_NUMBER() OVER (...) = 1` (DuckDB supports it too) |
| Tolerant conversion | `TRY_TO_NUMBER`, `TRY_TO_DATE` (Snowflake) vs `TRY_CAST` (DuckDB) → macro |
| Semi-structured | `VARIANT`, `:field::type`, `LATERAL FLATTEN` |
| Incremental | `materialized='incremental'`, `unique_key`, `incremental_strategy='merge'`, `is_incremental()` filter |
| Cost | Warehouse size, `AUTO_SUSPEND`, avoid `SELECT *` on large tables, query profile |

### Demo (15 min): a dbt model from A to Z

Live, in `default` mode so the room sees every action:

```text
Create a dbt model marts/fct_daily_sales: one row per day and per channel (channel), with the number of
non-cancelled orders and revenue. Start from stg_orders. Add a uniqueness test on the day+channel combination
(singular test or dbt_utils if available, otherwise singular test), document the grain, then run
dbt build --select fct_daily_sales and fix until everything passes.
```

Comment as it runs: Claude reads `stg_orders`, the `parse_amount` macro and `dbt_project.yml`; it **discovers** that `dbt_utils` is not installed and adapts; it executes and fixes.
Show the final diff (`git diff`): **human review is what validates**, not "tests OK".

---

## 2:00 — Exercise 2.2: migrate a Snowflake query to dbt (35 min, pairs)

The query [`sql/legacy/customer_ltv.sql`](../sql/legacy/customer_ltv.sql) (customer lifetime value, LTV) must become a model `marts/dim_customers.sql`.
Required approach: explore and list the problems of the query (Plan Mode) → validate the plan in pairs → implement → `dbt build` → compare the figures with the old logic and **explain every discrepancy**.

### Trainer notes

- Problems to bring out: 5 correlated subqueries on the same table, `order_count` including cancelled orders while `total_revenue` excludes them, `total_paid` inflated by multiple order versions, `REPLACE(',', '.')` which does not handle `1 234,50`, a useless `segment IN (...)` filter (all values are in it), non-portable `DATEDIFF`.
- **Deliberate trap**: most pairs will build `dim_customers` on `fct_orders`, which contains the fan-out bug. Their `total_paid` will be wrong and the test `unique_fct_orders_order_id` stays red. If a pair spots it: well done, but we fix it in HD3.
  If nobody spots it, ask at the debrief: "is your `dbt build` entirely green?".
- Solution: [`solutions/dbt_project/models/marts/dim_customers.sql`](../solutions/dbt_project/models/marts/dim_customers.sql) (relies on the corrected `fct_orders`).
- 🚀 For fast finishers: make `fct_orders` incremental (`merge` on `order_id`, filter on `updated_at`).

---

## 2:35 — 4.2 Optimise existing code (10 min)

### Key messages

An optimisation is a **refactoring with unchanged behaviour**. A 4-step method to impose on Claude:

1. **Measure** the existing code (time, memory) and **freeze the reference result** (CSV file or characterisation test);
2. **Diagnose**: where does the time go? (`iterrows`, filters repeated in a loop, `apply(axis=1)`, N queries instead of one);
3. **Rewrite**: pandas vectorisation, joins, or delegate to the SQL engine (DuckDB locally, Snowflake in production);
4. **Prove** that the result is identical (automatic comparison) and measure the gain.

The classic trap: the "optimised" version silently fixes a behaviour of the old one (e.g. which occurrence of a duplicated order is used) and **the figures change without anyone deciding it**. Every divergence must be made explicit and validated.

---

## 2:45 — Exercise 2.3: a sales dashboard (30 min) · front-end

Everyone builds a Streamlit page on the warehouse: 3 KPIs, a monthly chart, segment and channel filters. Check before the session that `pip install -e ".[dev,app,ds]"` was run (the README does it), and that a browser can open http://localhost:8501.

### Trainer notes

- The demo effect is immediate: the page works in a minute or two. Use the remaining time for **correctness**, not looks.
- Reference with no filter: **5,737,254 EUR, 18,095 orders, basket 317.06**. Diagnose gaps: **6,632,374 / 20,878** = the app reads `marts.fct_orders` (fan-out, a perfect hook for half-day 3); **5,785,943** = FX divided; **5,758,767** = no conversion.
- Ask: "where does the business rule live: in the app or in the warehouse?" (Filters in the app, business rules in dbt.)
- Solution, explained in the exercise sheet: [`solutions/app/dashboard.py`](../solutions/app/dashboard.py).

---

## 3:15 — Exercise 2.4: churn, the dataset and a baseline (30 min) · data science

Everyone writes `build_dataset(con, as_of)` in `src/retail_pipeline/churn_model.py`: one row per active customer, features from the past only, the churn label from the next 90 days. Then the AUC of a recency-only baseline.

### Trainer notes

- Reference at 2025-12-01: **1,546 active customers, 33.1% churn, baseline AUC 0.64**.
- Explain AUC in one sentence for non-data-scientists: "the probability that a customer who leaves gets a higher score than one who stays; 0.5 is a coin toss".
- The data has a real churn signal: customers order less and less before they stop. The model in 3.3 reaches 0.72.
- Watch for features computed with `<=` on `as_of`, or with no date filter: the 2031 anomaly orders then give negative recencies. The leakage test comes in 3.3.
- Solution, explained in the exercise sheet: `build_dataset` in [`solutions/src/retail_pipeline/churn_model.py`](../solutions/src/retail_pipeline/churn_model.py).

### Bonus for fast finishers: optimise the legacy report

The former Exercise 2.3, now a bonus with its solution in the sheet. Reference: ≈ 90 s → 0.2 s, 84 rows, zero difference ([`solutions/src/retail_pipeline/monthly_report.py`](../solutions/src/retail_pipeline/monthly_report.py)). Subtle point: the legacy report keeps the **first occurrence** of a duplicated order (`iloc[0]`); reproduce first, fix afterwards, and say so.

---

## 3:45 — Quiz and wrap-up (15 min)

**Quiz (6 min)**: the 8 questions in [questionnaire/quizzes.xlsx](../questionnaire/quizzes.xlsx) (one sheet per half-day), answered individually. Then give the answers ([solutions/quiz-answers.xlsx](../solutions/quiz-answers.xlsx)) and use the most-missed question to open the wrap-up.

1. Explore before producing, ask for sources to be cited, verify.
2. Grain, dialect and verification criterion in every code request.
3. Optimising = measure, freeze, rewrite, prove.
4. A dashboard or a model is checked like any code: against a figure you know is right.

**Open question for HD3**: "all our tests pass... but are our figures right?"
