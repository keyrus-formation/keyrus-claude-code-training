# Half-day 2 — Code exploration and AI-assisted development

**Themes covered**: 3. Code understanding and exploration · 4. AI-assisted development: data, models, apps
**Participant exercises**: [`exercises/HD2_exploration_development.md`](../exercises/HD2_exploration_development.md)

> The session start time is up to the organiser (e.g. 09:00 or 13:30). All timings below are offsets from the start of the session (0:00 to 4:00).

RetailCo has three parts, and this half-day gives each the same weight in talks, demos and exercises: **data engineering** (pipeline, dbt), **backend + front-end** (the FastAPI `api.py`, a Streamlit dashboard) and **data science** (the legacy churn score, the new churn dataset).

| Offset | Duration | Sequence | Format | Topic |
| --- | --- | --- | --- | --- |
| 0:00 | 10 min | Back to HD1: a `CLAUDE.md` shown on screen | Discussion | common |
| 0:10 | 25 min | 3.1 Explore an unfamiliar repository: one demo per part | Talk + demo | all three |
| 0:35 | 25 min | **Exercise 2.1** — Map RetailCo: pipeline, API, churn score | Individual practice | all three |
| 1:00 | 15 min | 3.2 Document the existing code: dbt docs, OpenAPI, model card | Demo | all three |
| 1:15 | 30 min | 4.1 Generate and modify code: three short demos (dbt, FastAPI, churn feature) | Talk + demo | all three |
| 1:45 | 15 min | Break | | |
| 2:00 | 35 min | **Exercise 2.2** — Migrate a Snowflake query to a dbt model | Pairs | data engineering |
| 2:35 | 10 min | 4.2 Optimise existing code: one slow spot per part | Talk | all three |
| 2:45 | 30 min | **Exercise 2.3** — A sales dashboard, checked against the API | Individual | backend + front-end |
| 3:15 | 30 min | **Exercise 2.4** — Churn: dataset, baseline, the legacy "AUC 1.0" | Individual | data science |
| 3:45 | 15 min | Quiz, wrap-up and HD3 preparation | Individual + discussion | common |

Minutes per topic (talks and demos split by their examples): data engineering ≈ 70, backend + front-end ≈ 63, data science ≈ 63, common ≈ 30 (recap, quiz, wrap-up), break 15. Exercise 2.2 is 5 minutes longer than 2.3 and 2.4 because it is done in pairs.

Before the session: `pip install -e ".[dev,app,ds,api]"` on the trainer machine and on every participant machine (the README does it); `dbt build` run once (1 failing test expected); a browser can open http://localhost:8501 (Streamlit) and http://127.0.0.1:8000/docs (API).

---

## 0:00 — Back to HD1 (10 min)

Display a volunteer's `CLAUDE.md` and compare it with the model solution ([`solutions/CLAUDE.md`](../solutions/CLAUDE.md)). Question to the room: "which business pitfalls did `/init` miss?"
Expected answer, one per part: the amount format and the multiple versions of an order (pipeline), split payments (dbt), no personal data and parameterised SQL in the API (backend), features strictly before the reference date and a time-based validation (churn). They all come back today.

---

## 0:10 — 3.1 Explore an unfamiliar repository (25 min: talk 10, demos 15)

### Key messages

Typical consultant situation: you arrive on an engagement, facing a repository with 300 dbt models, an API nobody documented, a model "in production" whose author has left, and 2 days to become operational.
Claude Code is particularly strong here: it reads fast, cross-references files and answers precise questions.

Funnel approach, with one example per part:

1. **Overview**: "explain the architecture of this repository: layers, data flows, technologies, entry points".
2. **Data flow**: "trace the path of an order from the raw CSV to `fct_orders`, file by file"; "from the HTTP request to the SQL: what does `GET /kpis` run?".
3. **Dependencies**: "which Python dependencies are actually imported? which extras does each module need?", "which dbt models depend on `stg_orders`?".
4. **Targeted questions**: "where are currencies handled?", "which route returns personal data?", "how is the churn label built?".
5. **Risk areas**: "which parts of the code look fragile or inconsistent to you? cite the lines".

Good practices:
- stay in Plan Mode or `default` mode: we explore, we do not modify anything;
- **ask for files and line numbers to be cited**, and check 1 or 2 claims yourself: Claude can be wrong on a detail;
- for a large repository, ask for exploration subagents ("use subagents to explore the dbt models, the API and the ML code in parallel"): the detail of the reads stays out of the main conversation, only the summary comes back;
- rely on native tools: `dbt ls --select +fct_orders`, `dbt docs generate` (`manifest.json` holds the lineage), FastAPI's `/openapi.json` (every route and parameter), `git log --stat` to see what changes.

### Demos (15 min, four prompts, all read-only)

**Demo 1 — data engineering (4 min): follow one order end to end.**

```text
Follow order O009237 from data/raw/orders.csv to fct_orders. At each step show its row(s),
the SQL lines responsible (file:line) and prove it with a query. Modify nothing.
```

| Step | What Claude should show | Where |
| --- | --- | --- |
| `raw.orders` | 2 rows: `delivered` (updated 2026-02-17), then `returned` (updated 2026-03-02); amount `'1 339,50'` as text | `data/raw/orders.csv` |
| `stg_orders` | 1 row: `returned`, 1339.50 | latest `updated_at` kept by the `qualify` at `stg_orders.sql:22`; amount parsed by `parse_amount` at `stg_orders.sql:14` |
| `fct_orders` | 1 row: `paid_amount` 1339.50, `is_fully_paid` true | payments join at `fct_orders.sql:22` |

Point out that every step comes with its query: that is "cite **and check**". Two of the pitfalls `/init` missed (order versions, amount format) show on one real order; keeping the *first* row of the file, as the legacy report does, would say `delivered`: wrong.

**Demo 2 — backend (4 min): from the route to the SQL.**

```text
List every route of src/retail_pipeline/api.py: method and path, parameters, the table it reads
and the SQL it runs (file:line). Prove each answer with one call through
fastapi.testclient.TestClient on retail_pipeline.api:app. Modify nothing.
```

Expected: `/health`; `/orders/{order_id}` on `marts.fct_orders` (line 49); `/customers/{customer_id}` on `staging.stg_customers` (line 58, `select *`); `/kpis` on `fct_orders` joined to `stg_customers` (lines 67–79), returning `revenue 7227658.5, orders 22796, average_basket 320.29`. Good runs also notice that `/customers/C00918` returns `first_name`, `last_name` and `email`, and that `/kpis` builds its SQL with f-strings (lines 69, 71). Stay neutral: "we note it; tests in HD3, security in HD4".

**Demo 3 — data science (4 min): what does the legacy score really measure?**

```text
What does src/retail_pipeline/legacy_churn.py really measure? Explain the population, how the
label is built, which features it uses and how it is evaluated, citing file:line. The handover
email says "AUC 1.0, ready for production": can we trust it? Prove your answer with a few lines
of pandas on features(); do not run main() (it writes churn_scores.csv). Modify nothing.
```

Expected: the label `churned` is `days_since_last > 90` (line 31) and `days_since_last` is itself a feature (line 28): the forest only learns a threshold, `roc_auc_score(churned, days_since_last)` is already 1.0 without any model. Also: random split (line 40), no seed (41), cancelled and future-dated orders counted (83 negative `days_since_last`), 1,893 customers, 42.7% labelled churned. Message: an AUC of 1.0 on churn is an alarm, not a success. Do not build anything now: Exercise 2.4 does it.

**Demo 4 — all three parts (3 min): the riskiest areas.**

```text
Ignore the git history: it tracks the training material, not this project. From reading the code
alone, what is the riskiest area in each part: data pipeline and dbt, API, churn score?
Cite file:line. Modify nothing.
```

Depending on the run, Claude usually names the payments join (`fct_orders.sql:22`) or the deduplication (`transform.py:45`); the f-string SQL (`api.py:69`) or the `select *` on customers (`api.py:58`); the label built from a feature (`legacy_churn.py:31`). **Do not validate or correct anything now**: "we note it, and come back to it in HD3 and HD4".

---

## 0:35 — Exercise 2.1: map RetailCo (25 min)

Deliverable: a `docs/ARCHITECTURE.md` file generated with Claude: a Mermaid diagram of the three parts, the dbt models and their grains, a table of the API routes with their SQL, a "Legacy churn score" section, the dependencies (with extras), the lineage of `fct_orders`, at least one risk per part and the open questions.
Success criterion: a newcomer understands the project after 5 minutes of reading, and **three claims, one per part, have been verified** (ticked in the document).
Most common inaccuracies: "`fct_orders` has one row per order", "`/kpis` returns revenue in EUR", "the churn model has an AUC of 1.0" (true as printed, meaningless as a result).

---

## 1:00 — 3.2 Document the existing code (15 min, demo)

Message: Claude can document code nobody documented, and each reader needs it where they already look. One example per part:

| Reader, where they look | Data engineering | Backend + front-end | Data science |
| --- | --- | --- | --- |
| Next developer: the code | docstrings in `transform.py` | docstrings on the routes of `api.py` | comments on how the label is built in `legacy_churn.py` |
| User of dbt or the API: the tool's own docs | `description` of models and columns in `_staging.yml` (dbt docs site) | FastAPI `summary`, `description`, `response_model`: they feed `/docs` and `/openapi.json` | none in RetailCo (would be a model registry entry) |
| Newcomer: the repository | `ARCHITECTURE.md` (exercise 2.1), `README` | the route table in `ARCHITECTURE.md` | a **model card**, `docs/model_card_legacy_churn.md`: purpose, population, label, features, validation, metrics, limits |

The point to land: generated docs describe what the code does, bugs included. The model card will say "AUC 1.0" and the `/kpis` docstring "sales KPIs" (next slide).

Demo prompts (pick two live, show the third as a diff you prepared):

```text
Complete the descriptions of the models and columns in dbt_project/models/staging/_staging.yml
from the SQL. Flag what you cannot infer. Change nothing else.
```

```text
Add a summary and a description to every route of src/retail_pipeline/api.py, stating the table
read and the unit of each figure. Do not change any logic. Then show what /docs displays.
```

```text
Write docs/model_card_legacy_churn.md for src/retail_pipeline/legacy_churn.py: purpose, population,
label, features, validation, metric, known limits. Describe what the code does, with file:line.
```

Key message: **generated documentation describes what the code does, not what it should do**. If the code is wrong (as it is here), the documentation faithfully describes the bug: the `/kpis` docstring will say "revenue" for a sum of mixed currencies that includes cancelled orders, and an honest model card has to say that the AUC of 1.0 comes from leakage, not from a good model. Always ask for an "assumptions and points to validate with the business" section. Revert the demo changes before moving on (`git restore .`, and delete `docs/model_card_legacy_churn.md`).

---

## 1:15 — 4.1 Generate and modify code (30 min: talk 15, demos 15)

### Key messages: five ingredients of a good code request

| Ingredient | dbt / SQL | FastAPI / Streamlit | scikit-learn |
| --- | --- | --- | --- |
| **Dialect and target** | "Snowflake SQL, portable via the project macros" | "FastAPI route, DuckDB opened read-only" | "scikit-learn ≥ 1.5, pandas" |
| **Grain / contract** | "one row per customer and per month" | "returns one JSON object per order; 404 if unknown" | "one row per active customer at `as_of`" |
| **Real names** | let Claude read `stg_orders` | let Claude read `api.py` and `config.py` | let Claude read the `stg_*` columns |
| **Verification** | `dbt build --select model+` | a `TestClient` test on a fixture DuckDB | AUC on a later date, next to a baseline |
| **Small steps** | staging, then mart | the route, then its test, then the app | the dataset, then the baseline, then the model |

### Tell Claude a rule once, not every day

Tell it as a story (slide "Tell Claude a rule once, not every day"). RetailCo wants its revenue; some orders are cancelled (never paid). Everyone knows a cancelled order is not revenue; Claude doesn't, unless told.
1. **Monday**: you ask for total revenue. Claude adds up every order, cancelled ones included (about €545k too much). You correct it.
2. **Tuesday**: new session, revenue by month. Claude has forgotten Monday: same mistake, same correction.
3. **Wednesday**: a colleague asks for revenue by customer. Same mistake, unnoticed: the wrong figure reaches the client report.
4. **The fix**: write the rule once, in a small text file in the project: "Revenue = orders not cancelled, converted to euros." Claude reads it by itself whenever it works on revenue, for the whole team. Link: the API said €7.23M and the dashboard €5.74M; cancelled orders are part of that gap.

One rule per part (bottom row): data, "an order appears twice in the file (delivered, then returned): keep its latest version"; app, "never show a customer's name or email"; model, "test on later dates, never on the past it learned from" (otherwise the legacy "AUC 1.0").

Line to say: "corrected Claude twice on the same thing? Write it down once." If asked how it works: the files live in `.claude/rules/`; a `paths:` header lists the files a rule is about, so Claude Code loads it only when Claude works on them; `CLAUDE.md` is loaded in every session, for what applies everywhere. What each RetailCo rule file holds:

| Stack | What to specify | Where in RetailCo |
| --- | --- | --- |
| dbt / Snowflake | `QUALIFY ROW_NUMBER() = 1` for dedup; `TRY_TO_NUMBER` vs `TRY_CAST` through a macro; incremental `merge` on `unique_key`; warehouse size, `AUTO_SUSPEND`, no `SELECT *` on large tables | `.claude/rules/dbt.md` |
| FastAPI | parameterised SQL only (`?`); no name or email in a response; one `TestClient` test per route on a fixture DuckDB | `.claude/rules/api.md` |
| Streamlit | warehouse opened read-only, path from `DUCKDB_PATH`; business rules in dbt, filters in the app | `.claude/rules/api.md` (covers `app/`) |
| scikit-learn | features strictly before `as_of`, label after; time-based validation, never a random split; fixed seeds; a baseline next to every score | `.claude/rules/ml.md` |

Show one of the rule files: its `paths:` header means it is loaded only when Claude works on those files (HD1, path-scoped rules).

### Demos (15 min, three short demos, `default` mode so the room sees every action)

**Demo 1 — dbt (5 min).**

```text
Create a dbt model marts/fct_daily_sales: one row per day and per channel, with the number of
non-cancelled orders and revenue, from stg_orders. Add a uniqueness test on day + channel
(singular test, or dbt_utils if installed), document the grain, then run
dbt build --select fct_daily_sales and fix until everything passes.
```

Narrate: Claude reads `stg_orders`, the `parse_amount` macro and `dbt_project.yml`; it **discovers** that `dbt_utils` is not installed and writes a singular test; it builds and fixes.

**Demo 2 — FastAPI + test (5 min).**

```text
Add GET /orders/{order_id}/payments to src/retail_pipeline/api.py: the payments of one order
(payment_id, method, amount) from staging.stg_payments, parameterised SQL, 404 if the order does
not exist. Write tests/test_order_payments.py with fastapi.testclient.TestClient on a tiny fixture
DuckDB (DUCKDB_PATH set with monkeypatch): one order with two payments, and an unknown order.
Run pytest and fix until green.
```

Narrate: Claude loads `.claude/rules/api.md` because it touches `api.py` (parameterised SQL, fixture DuckDB, never `data/retail.duckdb`); it reuses `_one()`/`get_con()`; it builds the fixture with `stg_orders` and `stg_payments`. Then call the real route: `O000012` has **two payments, card 153.31 and voucher 153.31 = 306.62**, while `GET /orders/O000012` says `paid_amount 153.31, is_fully_paid false`: the fan-out of `fct_orders` hidden by `fetchone()`. Keep it for HD3.

**Demo 3 — data science (5 min).**

```text
Write src/retail_pipeline/features.py with spend_features(con, as_of): one row per customer with
orders_365d and spend_eur_365d, from non-cancelled orders of staging.stg_orders in the 365 days
strictly before as_of, converted to EUR with FX_TO_EUR from config.py. Add a test on a tiny
in-memory DuckDB proving that an order dated as_of or later changes nothing. Run it, then print
the number of customers and the total spend at as_of = 2025-12-01.
```

Expected at 2025-12-01: **1,796 customers, 10,449 orders, €3,239,239.74**. Narrate: the time cut-off is written as `< as_of` and **tested**, which is exactly what the legacy score lacks; the 2031 anomaly orders cannot leak in.

After the three demos: show `git diff` and say it once: **human review is what validates**, not "tests OK". Then revert: `git restore .` for the modified files, and delete the new ones that `git status` lists (`fct_daily_sales.sql` and its test, `tests/test_order_payments.py`, `src/retail_pipeline/features.py` and its test). Check `git status` is clean: HD3 needs the shipped `api.py`.

---

## 2:00 — Exercise 2.2: migrate a Snowflake query to dbt (35 min, pairs) · data engineering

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
2. **Diagnose**: where does the time go? (`iterrows`, filters repeated in a loop, `apply(axis=1)`, N queries instead of one, an app that recomputes everything on every click);
3. **Rewrite**: pandas vectorisation, joins, delegate to the SQL engine (DuckDB locally, Snowflake in production), cache;
4. **Prove** that the result is identical (automatic comparison) and measure the gain.

One slow spot per part of RetailCo:

| Part | Slow code | Rewrite | Proof |
| --- | --- | --- | --- |
| Data engineering | `legacy_report.py`: `iterrows` over ~50,000 lines, ~90 s | one DuckDB query | 84 rows, zero difference, ~0.2 s (Bonus A) |
| Data science | `legacy_churn.features()`: `iterrows` over 2,000 customers, ~3 s | one `groupby` | 1,893 rows, 7 columns identical, ~0.1 s (Bonus B) |
| Front-end | a Streamlit page re-runs its whole SQL on every filter click | `@st.cache_data` on the query, filters in pandas | same KPIs with and without cache: 5,737,254 / 18,095 / 317.06 |

The classic trap: the "optimised" version silently fixes a behaviour of the old one (which occurrence of a duplicated order is used; cancelled orders in the churn features) and **the figures change without anyone deciding it**. Every divergence must be made explicit and validated: reproduce first, fix afterwards, and say so.

---

## 2:45 — Exercise 2.3: a sales dashboard, checked against the API (30 min) · backend + front-end

Step 1 (20 min): everyone builds a Streamlit page on the warehouse: 3 KPIs, a monthly chart, segment and channel filters. Step 2 (10 min): compare with `GET /kpis` of the API and explain the gap in `docs/BACKLOG.md`.

### Trainer notes

- The demo effect is immediate: the page works in a minute or two. Use the remaining time for **correctness**, not looks.
- Reference with no filter: **5,737,254 EUR, 18,095 orders, basket 317.06**. Diagnose gaps: **6,632,374 / 20,878** = the app reads `marts.fct_orders` (fan-out); **5,785,943** = FX divided; **5,758,767** = no conversion.
- Step 2: the API says **7,227,658.50 / 22,796 / 320.29**. Expected breakdown: fan-out of `fct_orders` −901,410.62 (−2,796 rows) → 6,326,247.88; cancelled orders −545,337.86 (1,829) → 5,780,910.02; future-dated orders −22,143.40 (76) → 5,758,766.62; FX −21,512.46 → 5,737,254.16. Ask who noticed the f-string SQL (`?segment=x' or '1'='1` returns everything): that is the bridge to HD3 (tests) and HD4 (security).
- Ask: "where does the business rule live: in the app, in the API, or in the warehouse?" (Filters in the app, business rules in dbt; today the rule is written twice and the two copies disagree.)
- Solutions, explained in the sheet: [`solutions/app/dashboard.py`](../solutions/app/dashboard.py); the fixed API is [`solutions/src/retail_pipeline/api.py`](../solutions/src/retail_pipeline/api.py) (do not hand it out: it is the HD3 exercise).

---

## 3:15 — Exercise 2.4: churn, the dataset, a baseline and the legacy score (30 min) · data science

Step 1 (20 min): everyone writes `build_dataset(con, as_of)` in `src/retail_pipeline/churn_model.py`, then the AUC of a recency-only baseline. Step 2 (10 min): explain why `legacy_churn.py` reports an AUC of 1.0.

### Trainer notes

- Reference at 2025-12-01: **1,546 active customers, 33.1% churn, baseline AUC 0.64**.
- Explain AUC in one sentence for non-data-scientists: "the probability that a customer who leaves gets a higher score than one who stays; 0.5 is a coin toss".
- The data has a real churn signal: customers order less and less before they stop. The model in 3.3 reaches 0.72 (vs 0.65 for the baseline at 2026-03-01).
- Watch for features computed with `<=` on `as_of`, or with no date filter: the 2031 anomaly orders then give negative recencies.
- Step 2: `features()` gives **1,893 customers, 42.7% "churned", 83 negative `days_since_last`**, and `days_since_last` alone has an AUC of **1.0**: the label is a threshold on a feature (`legacy_churn.py:28` and `:31`). Other flaws: everyone who ever ordered, cancelled orders counted, random split, no seed. Ask the room what they would tell the client in one sentence ("the score ranks customers by days since last order; the honest figure is 0.64").
- Solution, explained in the sheet: `build_dataset` in [`solutions/src/retail_pipeline/churn_model.py`](../solutions/src/retail_pipeline/churn_model.py).

### Bonuses for fast finishers

- **A — legacy report** (data engineering): ≈ 90 s → 0.2 s, 84 rows, zero difference ([`solutions/src/retail_pipeline/monthly_report.py`](../solutions/src/retail_pipeline/monthly_report.py)). Subtle point: the legacy report keeps the **first occurrence** of a duplicated order (`iloc[0]`); reproduce first, fix afterwards, and say so.
- **B — legacy churn features** (data science): ≈ 3 s → 0.1 s with one `groupby`, 1,893 rows identical; the solution code is in the sheet. Same subtle point: keep the flaws, the fix is the new model.

---

## 3:45 — Quiz and wrap-up (15 min)

**Quiz (6 min)**: the 8 questions in [questionnaire/quizzes.xlsx](../questionnaire/quizzes.xlsx) (one sheet per half-day), answered individually. Then give the answers ([solutions/quiz-answers.xlsx](../solutions/quiz-answers.xlsx)) and use the most-missed question to open the wrap-up.

1. Explore before producing, ask for sources to be cited, verify: a dbt model, a route and a model all say what they are meant to do, not what they do.
2. Dialect, grain or contract, and a verification criterion in every code request: `dbt build`, a `TestClient` test, an AUC on a later date next to a baseline.
3. Optimising = measure, freeze, rewrite, prove.
4. A dashboard, an API or a model is checked like any code: against a figure you know is right (5,737,254 EUR; AUC 0.64, not 1.0).

**Open question for HD3**: "all our tests pass... but are our figures right?" Today's backlog: the fan-out of `fct_orders`, the API's €7.2 M, the legacy score's AUC 1.0.
