# HD3 — Make it reliable and equip it

Create a `fix/<your-name>` branch before you start.

Today each part of RetailCo gets its own test-first exercise: fix the pipeline's bugs (3.1, data engineering), test and fix the API and the dashboard (3.2, backend + front-end), train and test the churn model (3.3, data science). Then automate something (3.4: one option per part, plus a generic one). Each exercise ends with a solution: try first, then open it.

| Exercise | Part of RetailCo | Topic | Time |
| --- | --- | --- | --- |
| 3.1 The bug hunt | `transform.py`, `fct_orders.sql` | data engineering | 35 min |
| 3.2 Test the API and the dashboard without a browser | `api.py`, `app/dashboard.py` | backend + front-end | 25 min |
| 3.3 Train the churn model, without cheating | `churn_model.py` (vs `legacy_churn.py`) | data science | 25 min |
| 3.4 Automate something | your choice: A data science, B generic, C backend, D data engineering | common | 25 min |

---

## Exercise 3.1 — The bug hunt (35 min) · data engineering

> Message from management control: "Revenue in the `fct_orders` table is higher than in accounting,
> and yet some large B2B orders show no amount at all. The dollar amounts look odd too.
> And the return rate is much lower than what customer service sees."

The Python pipeline (`src/retail_pipeline/transform.py`) and the dbt model `fct_orders` contain **4 bugs**. All existing unit tests pass.

Ready-made prompt to start:

```text
Management control says: <paste the message above>.
Investigate src/retail_pipeline/transform.py and dbt_project/models/marts/fct_orders.sql.
For each bug you suspect: first write a pytest test (or a dbt test) that FAILS on the
current code and show me the failure; then fix the root cause with no unrelated change;
then run pytest -q and the dbt build; then quantify the impact (rows and euros).
Do not modify existing tests, do not add DISTINCT to hide duplicates, do not swallow exceptions.
```

Fill this table as you go, and commit each fix separately (`fix(scope): description`):

| # | File / function | Cause | Test added | Impact |
| --- | --- | --- | --- | --- |
| | | | | |

Stuck? Hints, one at a time: (1) compare `count(*)` and `count(distinct order_id)` in `fct_orders`; (2) what does `parse_amount('1 234,50')` return?; (3) an order appears twice in `orders.csv`: which status does the pipeline keep?; (4) 100 USD is how much in euros?

<details>
<summary><b>Solution — explained</b></summary>

| # | File / function | Cause | Fix | Impact |
| --- | --- | --- | --- | --- |
| B1 | `transform.parse_amount` | replaces the comma but not the space: `'1 234,50'` → `float('1 234.50')` → `ValueError`, swallowed → `None` | remove all spaces (also non-breaking ones) before converting | **366 orders** without an amount, ≈ **€572k** of revenue ignored |
| B2 | `transform.clean_orders` | sorts by `updated_at` ascending, then `keep="first"`: keeps the **oldest** version of an order | `keep="last"` | **1,000 orders** with a stale status: returns not seen, return rate too low |
| B3 | `transform.clean_orders` | divides by the rate; `FX_TO_EUR` is the value of one unit in EUR, so you must multiply | `total_amount * currency.map(FX_TO_EUR)` | **4,058 orders** in USD/CHF wrong: 100 USD → €108.70 instead of €92 |
| B4 | `fct_orders.sql` and `transform.build_order_facts` | joins `payments` directly; an order with 2 payments (card + voucher) gives 2 rows (fan-out) | aggregate payments per `order_id` **before** the join | **2,796 duplicate rows**, revenue inflated by ≈ **€901k**; dbt test `unique_fct_orders_order_id` fails |

The fixed `fct_orders.sql`, simplified (full file in `solutions/dbt_project/models/marts/`):

```sql
with orders as (select * from {{ ref('stg_orders') }}),
payments_per_order as (          -- one row per order BEFORE joining: no fan-out
    select order_id, sum(amount) as paid_amount, count(*) as payment_count
    from {{ ref('stg_payments') }} group by order_id
)
select o.*, coalesce(p.paid_amount, 0) as paid_amount, coalesce(p.payment_count, 0) as payment_count,
       coalesce(p.paid_amount, 0) >= o.total_amount as is_fully_paid
from orders o left join payments_per_order p on p.order_id = o.order_id
```

The tests (full file: `solutions/tests/test_regressions.py`): `parse_amount` on `'1 234,50'`, `'12 345 678,90'` and a non-breaking space; `clean_orders` keeps the latest version; 100 USD becomes €92; `build_order_facts` gives one row for an order with a split payment. 6 of them fail on the original code, all pass after the fixes. After the fix, `dbt build` is fully green.

Why these rules: a test that fails first proves it catches the bug; a `DISTINCT` would hide the duplicate rows but keep the wrong `paid_amount`; aggregating before the join fixes the cause.

Which bugs Claude finds alone: usually B4 (the dbt test is red) quickly; B1 and B3 thanks to the "Business pitfalls" in your `CLAUDE.md` from half-day 1; B2 is the one most often missed. **Business context is what lets the agent find business bugs.**

</details>

---

## Exercise 3.2 — Test the API and the dashboard without a browser (25 min) · backend + front-end

RetailCo has two front doors on the same data: the **API** `src/retail_pipeline/api.py` (FastAPI, used by the CRM) and the **dashboard** `app/dashboard.py` you built in Exercise 2.3 (Streamlit, used by sales leadership). In 2.3 you found that they disagree (`GET /kpis` says €7.2 M, the dashboard €5.7 M) and you wrote the causes in `docs/BACKLOG.md` under "API /kpis: to fix in half-day 3". Today you turn that backlog into tests, see them fail, then fix the API.

Neither needs a browser:
- **FastAPI's `TestClient`** calls the endpoints in the same Python process, as if over HTTP: `client.get("/kpis").json()`.
- **Streamlit's `AppTest`** (`streamlit.testing.v1`) runs the dashboard script, then lets you read the KPIs and click the filters from pytest.

Both read their database path from the `DUCKDB_PATH` environment variable, so a test can point them to a tiny database it builds itself. **Never test against `data/retail.duckdb`**: you would not know the right answer without trusting the code.

**Step 1 — the API (15 min).** Ready-made prompt:

```text
Extend tests/test_api.py (keep test_health) for src/retail_pipeline/api.py with FastAPI's
TestClient. Build a tiny DuckDB file in tmp_path, never data/retail.duckdb:
- staging.stg_customers (customer_id, first_name, last_name, email, city, segment, signup_date):
  C1 Ana Silva ana@x.com Lyon VIP 2024-01-01; C2 Ben Ross ben@x.com Nice B2C 2024-02-01
- staging.stg_orders (order_id, customer_id, order_ts, channel, status, currency, total_amount):
  O1 C1 2026-01-05 web delivered EUR 100; O2 C2 2026-01-06 store delivered USD 100;
  O3 C2 2026-02-06 web cancelled EUR 999; O4 C1 2031-01-01 web delivered EUR 999
- marts.fct_orders (order_id, customer_id, total_amount, paid_amount, is_fully_paid): O1 only
Point the API to it with monkeypatch.setenv("DUCKDB_PATH", ...). Test that:
- GET /kpis returns revenue 192.0 (100 + 100 x 0.92), 2 orders, average basket 96.0;
- GET /kpis?segment=VIP returns revenue 100.0;
- GET /kpis?segment=x' or '1'='1 returns 0 orders (no SQL injection);
- GET /customers/C1 returns the segment but no first_name, last_name or email;
- GET /orders/NOPE is a 404.
Run them on the current api.py and show me which ones fail and why. Do NOT change the tests.
Then fix api.py: bound ? parameters instead of f-strings; KPIs from staging.stg_orders,
converted to EUR with FX_TO_EUR from config.py, without cancelled or future-dated orders (the
rules of app/dashboard.py); /customers returns only customer_id, city, segment, signup_date.
Run pytest -q.
```

Commit the tests and the fix separately (`test(api): ...`, then `fix(api): ...`): the history then shows the red before the green. Then look at the real figures: `uvicorn retail_pipeline.api:app --reload`, open http://127.0.0.1:8000/docs and try `GET /kpis` (stop it with `Ctrl+C`).

**Step 2 — the dashboard (10 min).** Ready-made prompt (`/clear` first):

```text
Add tests/test_dashboard.py for app/dashboard.py with streamlit.testing.v1.AppTest.
Build a tiny DuckDB file in tmp_path with staging.stg_customers (C1 VIP, C2 B2C) and the same
4 orders in staging.stg_orders as tests/test_api.py. Point the app to it with
monkeypatch.setenv("DUCKDB_PATH", ...). Test that:
- the app runs without exception;
- revenue = 192 and orders = 2 (cancelled and future orders excluded, USD converted);
- selecting segment VIP in the sidebar gives revenue 100.
Show me one test failing first by breaking the app on purpose (divide by the FX rate), then put it back.
```

Check: `pytest -q` is green, and **the API and the dashboard give the same answer on the same rows: 192, 2 orders, 100 for VIP**.

<details>
<summary><b>Solution — explained</b></summary>

Full files: `solutions/tests/test_api.py`, `solutions/src/retail_pipeline/api.py`, `solutions/tests/test_dashboard.py`.

**The API tests** share one fixture: the tiny warehouse, then a `TestClient` on the app.

```python
@pytest.fixture
def client(tmp_path, monkeypatch):
    db = tmp_path / "w.duckdb"
    c = duckdb.connect(str(db))
    ...                                   # the 2 customers, 4 orders, 1 fct_orders row
    c.close()
    monkeypatch.setenv("DUCKDB_PATH", str(db))
    return TestClient(app)

def test_kpis_exclude_cancelled_and_future_and_convert_fx(client):
    assert client.get("/kpis").json() == {"revenue": 192.0, "orders": 2, "average_basket": 96.0}

def test_kpis_filter_is_not_injectable(client):
    r = client.get("/kpis", params={"segment": "x' or '1'='1"})
    assert r.status_code == 200
    assert r.json()["orders"] == 0

def test_customer_has_no_personal_data(client):
    body = client.get("/customers/C1").json()
    assert body["segment"] == "VIP"
    assert not {"first_name", "last_name", "email"} & body.keys()
```

(plus `test_kpis_segment_filter` and `test_unknown_order_is_404`). On the shipped `api.py`, **3 of the 5 fail, for the right reasons**:

| Test | Shipped `api.py` | Why |
| --- | --- | --- |
| KPIs = 192, 2 orders, basket 96 | **red**: 100.0, 1 order, basket 100.0 | reads `marts.fct_orders` instead of applying the revenue rules to `stg_orders`; no FX conversion |
| VIP filter = 100 | green | a guard: it proves the fix keeps the legitimate filter working |
| injection returns 0 orders | **red**: 1 order | `f" and c.segment = '{segment}'"` becomes `c.segment = 'x' or '1'='1'`: always true |
| no personal data | **red**: `first_name`, `last_name`, `email` returned | `select *` on `stg_customers` |
| unknown order → 404 | green | a guard |

Why the fixture has a one-row `fct_orders`: the shipped API reads that table. Without it, the tests would crash on "table does not exist" and prove nothing about the figures. With it, the shipped code runs and fails on the **numbers**.

**The fix** (`solutions/src/retail_pipeline/api.py`):

```python
FX_SQL = ("case o.currency "
          + " ".join(f"when '{c}' then {r}" for c, r in FX_TO_EUR.items()) + " end")

@app.get("/customers/{customer_id}")
def get_customer(customer_id: str, con: Con) -> dict:
    customer = _one(con, """select customer_id, city, segment, signup_date
                            from staging.stg_customers where customer_id = ?""", [customer_id])
    ...

@app.get("/kpis")
def kpis(con: Con, segment: str | None = None, channel: str | None = None) -> dict:
    return _one(con, f"""
        select coalesce(round(sum(o.total_amount * {FX_SQL}), 2), 0)::double as revenue,
               count(*)                                                    as orders,
               round(sum(o.total_amount * {FX_SQL}) / nullif(count(*), 0), 2)::double
                                                                           as average_basket
        from staging.stg_orders o
        left join staging.stg_customers c using (customer_id)
        where o.status <> 'cancelled'
          and o.order_ts <= current_timestamp
          and (? is null or c.segment = ?)
          and (? is null or o.channel = ?)
    """, [segment, segment, channel, channel])
```

How to read it:
- **`?` parameters**: DuckDB receives the SQL and the values separately, so `x' or '1'='1` is a segment name that matches nothing, never SQL. `(? is null or c.segment = ?)` gives one query for "no filter" and "filter". The f-string that stays (`FX_SQL`) only pastes constants from `config.py`, never a value from the request: that is the line between safe and unsafe.
- **Explicit columns** in `/customers`: personal data cannot leak by accident when someone adds a column to `stg_customers`.
- **Same rules as the dashboard**: `stg_orders` (one row per order), FX from `config.py`, no cancelled orders, no future-dated anomalies. `nullif(count(*), 0)` avoids a division by zero when a filter matches nothing (basket `null`, revenue `0.0`).

**On the real warehouse** (`data/retail.duckdb`, before the dbt rebuild of 3.1):

| Request | Shipped API | Fixed API |
| --- | --- | --- |
| `GET /kpis` | €7,227,658.50 · 22,796 orders · basket 320.29 | **€5,737,254.16 · 18,095 orders · basket 317.06** |
| `GET /kpis?segment=VIP` | €3,431,202.50 | €2,740,318.06 |
| `GET /kpis?segment=x' or '1'='1` | 22,796 orders: everything | 0 orders |
| `GET /customers/C00918` | first name, last name, **email** | `customer_id`, `city` (Nantes), `segment` (B2C), `signup_date` |
| `GET /orders/O000012` | `paid_amount` 153.31 of 306.62, `is_fully_paid` false | same: see below |

The fixed `/kpis` is **exactly the dashboard** (5,737,254 · 18,095 · 317.06): two front doors, one definition.

`/orders/O000012` was paid by card 153.31 + voucher 153.31. The shipped `fct_orders` has **two rows** for it (the fan-out of bug B4) and `fetchone()` silently returns the first one. No change in `api.py` fixes this: the cause is in the dbt model. Once `fct_orders` is rebuilt with the 3.1 fix (`dbt build`), the same endpoint returns `paid_amount` 306.62 and `is_fully_paid` true. Fix the cause where it lives.

**The dashboard tests** (`solutions/tests/test_dashboard.py`) follow the same pattern:

```python
def run(tmp_path, monkeypatch, **kw):
    db = tmp_path / "w.duckdb"
    make_db(db, **kw)                       # the 2 customers and 4 orders
    monkeypatch.setenv("DUCKDB_PATH", str(db))
    at = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not at.exception
    return at

def test_kpis_exclude_cancelled_and_future_and_convert_fx(tmp_path, monkeypatch):
    kpis = {m.label: m.value for m in run(tmp_path, monkeypatch).metric}
    assert kpis["Revenue (EUR)"] == "192"   # 100 EUR + 100 USD x 0.92
    assert kpis["Orders"] == "2"

def test_segment_filter(tmp_path, monkeypatch):
    at = run(tmp_path, monkeypatch)
    at.sidebar.multiselect[0].select("VIP").run()
    assert {m.label: m.value for m in at.metric}["Revenue (EUR)"] == "100"
```

`APP` is `app/dashboard.py` at the root of the project. Breaking it on purpose: with a division, revenue becomes 100 + 100 / 0.92 = 208.70 and the test fails. The solution file also tests the "Customers at risk" section of the case study (half-day 4): no email column, and a clear message when the table does not exist yet.

Why it works:
- **A tiny database you built by hand**: you know the right answer (192) without trusting the code. Each row tests one rule: the USD row tests FX, the cancelled row the status filter, the 2031 row the future-date filter.
- **One fixture, two front doors**: the API and the dashboard are checked against the same expected figures, so they cannot drift apart again without a red test.
- **A test you have never seen fail proves nothing**: the 3 red API tests and the broken FX division are your proof.

</details>

---

## Exercise 3.3 — Train the churn model, without cheating (25 min) · data science

In half-day 2 you built `build_dataset(con, as_of)` and a baseline (AUC 0.64), and you found why the legacy score `legacy_churn.py` announces "AUC 1.0": its label is a threshold on one of its own features. Now do it properly, test first: prove there is no leakage, then train a real model and test it **the way it will be used**: trained on the past, evaluated on a later date. Your honest AUC will be lower than 1.0, and it will be the only one of the two you can trust.

Ready-made prompt:

```text
1. Add tests/test_churn_model.py with a tiny in-memory DuckDB fixture (3 customers, a few
   orders), never data/retail.duckdb. Test that: a customer with no order in the 180 days
   before as_of is not in the dataset; a cancelled order after as_of does not count, so that
   customer has churned; recency_days is exact for one customer; and NO LEAKAGE: inserting an
   order after as_of changes the label only, never a feature.
2. In src/retail_pipeline/churn_model.py add train(df) (scikit-learn Pipeline: StandardScaler +
   LogisticRegression) and evaluate(model, df) returning the AUC of the model and of the
   recency-only baseline. Train at as_of 2025-12-01, evaluate at as_of 2026-03-01.
   Never a random train/test split. Print the metrics.
3. In 5 lines, compare with src/retail_pipeline/legacy_churn.py (read it, do not run it): label,
   dates the features may see, split, baseline, reported AUC.
```

Check: **test AUC 0.72 for the model vs 0.65 for recency alone**, 1,504 customers, 33.8% churn at 2026-03-01.

<details>
<summary><b>Solution — explained</b></summary>

Full files: `solutions/src/retail_pipeline/churn_model.py` and `solutions/tests/test_churn_model.py`.

**The leakage test** is the most important one:

```python
def test_no_leakage_from_orders_after_as_of(con):
    before = build_dataset(con, AS_OF).set_index("customer_id")[FEATURES]
    con.sql("insert into staging.stg_orders "
            "values ('C2', timestamp '2026-03-05 10:00', 'delivered')")
    after = build_dataset(con, AS_OF).set_index("customer_id")
    assert after[FEATURES].equals(before)   # features unchanged
    assert after.loc["C2", "churned"] == 0  # only the label sees the future
```

If a feature uses `<=` instead of `<` on `as_of`, or forgets the date filter, this test fails. Leakage is the data-science bug that gives brilliant scores in the notebook and a useless model in production.

**The model**:

```python
def train(train_df):
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    return model.fit(train_df[FEATURES], train_df["churned"])

model = train(build_dataset(con, date(2025, 12, 1)))
metrics = evaluate(model, build_dataset(con, date(2026, 3, 1)))
# {'auc_model': 0.718, 'auc_recency_baseline': 0.645, 'churn_rate': 0.338, 'customers': 1504}
```

How to read it:
- **Time-based validation**: the model learns from customers at 2025-12-01 and is tested on customers at 2026-03-01, which it has never seen. A random split would mix the same period in train and test and overestimate the score.
- **0.72 vs 0.65**: the extra features (order frequency, its trend, segment, tenure) add real information on top of recency. Customers who are leaving order less and less before they stop.
- **`StandardScaler`**: puts days and counts on the same scale, so the logistic regression treats them fairly.

**Legacy score vs your model** (step 3):

| | `legacy_churn.py` | `churn_model.py` |
| --- | --- | --- |
| Label | no order in the 90 days before 2026-09-01, i.e. `days_since_last > 90` | no order in the 90 days **after** `as_of` |
| What the features may see | all orders, including the label period, cancelled and 2031 orders (83 customers get a negative `days_since_last`) | orders strictly before `as_of`, not cancelled |
| Split | random 70/30, no seed | trained at 2025-12-01, tested at 2026-03-01 |
| Baseline | none | recency alone: 0.65 |
| Reported AUC | **1.0** (with any seed) | **0.72** |

The 1.0 is not a great model, it is a model reading the answer: the label is `days_since_last > 90` and `days_since_last` is a feature. Even without that column, a random split still gives about 0.76, because `n_orders` and `total` are computed over the same period as the label. Only a time cut-off and a time-based test remove the leak.

</details>

---

## Exercise 3.4 — Automate something (25 min) · common

Choose one: one option per part of RetailCo, plus a generic one. Each option has a ready, explained answer below.

**A. A skill for models · data science.** Write `/model-card <file>` in `.claude/skills/model-card/SKILL.md`: it reads a machine-learning script and writes a model card (target, features and the dates they may see, data scope, validation, metrics against a baseline, leakage risks, verdict). Test it on `src/retail_pipeline/legacy_churn.py`, then on your `churn_model.py`. Ready-made prompt:

```text
Create the project skill .claude/skills/model-card/SKILL.md. It takes a Python file as argument,
only reads (allowed-tools: Read, Grep, Glob), and writes a short Markdown model card: target and
its dates, each feature with the dates it may see, cancelled/future rows included or not,
split (random or time-based, seed), baseline, reported metrics and whether to trust them,
verdict with the three changes to make first. Write a description that makes Claude load it
when asked to document or review a model. Then run /model-card src/retail_pipeline/legacy_churn.py.
```

**B. A `Stop` hook · generic.** A hook that runs `pytest -q` at the end of each Claude response and, on failure, sends the failing tests back to Claude (exit code 2). What happens if the tests stay red? (The JSON received by the hook contains `stop_hook_active`.)

**C. A nightly API smoke test · backend.** A script `scripts/api_smoke.sh` that starts the API with `uvicorn`, then calls `claude -p` in `dontAsk` mode, with `curl` on the local API as its only command, to write `reports/api_smoke.md`: one PASS/FAIL line per check (`/health` is ok; `/kpis` revenue within 1% of the dashboard's €5,737,254; the injection `?segment=x' or '1'='1` returns 0 orders; `/customers/C00918` has no name or email; `/orders/O000012` is fully paid). Run it on the shipped API (`git stash` your 3.2 fix, or run it on a colleague's machine), then on yours.

**D. The dbt MCP server · data engineering.** Prerequisite: `uv` installed. Plug it in, then use it to produce the matrix "model → tests → untested columns":

```bash
claude mcp add dbt \
  -e DBT_PROJECT_DIR="$PWD/dbt_project" -e DBT_PATH="$(which dbt)" -e DBT_PROFILES_DIR="$PWD/dbt_project" \
  -- uvx dbt-mcp
```

<details>
<summary><b>Solution — explained</b></summary>

**A. The skill** — `.claude/skills/model-card/SKILL.md`:

```markdown
---
name: model-card
description: Writes a model card for a machine-learning script (target, features and their dates, data scope, validation, metrics against a baseline, leakage risks, verdict). Use when asked to document, review or explain a model or a score.
argument-hint: <python file>
allowed-tools: Read, Grep, Glob
---
Write a model card for `$ARGUMENTS`. Read the file and the tables or functions it uses.
1. Target: how the label is computed, over which dates.
2. Features: one line each, with the dates it may see. Flag any feature computed after the
   reference date, or from the same information as the label: that is leakage.
3. Data scope: are cancelled or future-dated rows included?
4. Validation: random or time-based split? Seeds fixed? Is there a simple baseline
   (e.g. recency only)?
5. Metrics: the reported figures, and whether you trust them, in one sentence each.
6. Verdict: ready or not ready for production, and the three changes to make first.
Short Markdown report, citing file:line. Do not edit or run anything.
```

On `legacy_churn.py` a good card says:
- **Target**: `churned` = no order in the 90 days before 2026-09-01 (line 31), i.e. `days_since_last > 90`.
- **Leakage**: `days_since_last` (line 28) **is** the label's information, so the AUC of 1.0 measures nothing. `n_orders`, `total`, `n_cancelled` are computed over all orders, including the label period.
- **Scope**: cancelled orders are counted, and the 2031 orders give 83 customers a negative `days_since_last`.
- **Validation**: random 70/30 split (line 40), no `random_state` on the split or the forest, no baseline.
- **Verdict**: not ready. Cut features at a reference date, label on the 90 days after, validate on a later date against the recency baseline. That is exactly `churn_model.py` (Exercise 3.3: 0.72 vs 0.65), and the card on that file should say "ready to pilot".

Why a skill: an occasional, multi-step procedure that every data scientist of the team reuses, on any model. The `description` is what makes Claude load it automatically when someone asks "can we trust this score?". `allowed-tools` keeps it read-only.

**B. The Stop hook** — add to `.claude/settings.json`, next to `PreToolUse` and `PostToolUse`:

```json
"Stop": [
  { "hooks": [ { "type": "command", "command": "\"$CLAUDE_PROJECT_DIR\"/.claude/hooks/run-tests.sh" } ] }
]
```

and `.claude/hooks/run-tests.sh`:

```bash
#!/usr/bin/env bash
input=$(cat)
# Already continuing because of this hook: let Claude stop, or it loops forever.
if [ "$(echo "$input" | jq -r '.stop_hook_active')" = "true" ]; then exit 0; fi
if ! out=$(pytest -q 2>&1); then
  echo "Tests are failing. Fix them before you finish:" >&2
  echo "$out" | tail -20 >&2
  exit 2          # exit 2 = Claude must continue, stderr is sent back to it
fi
exit 0
```

The answer to the question: if the tests stay red, Claude would be sent back forever. `stop_hook_active` is `true` when Claude is already continuing because of a Stop hook; exiting 0 then gives it **one** retry, not an infinite loop. It works the same for the pipeline, API and model tests: that is why it is the generic option.

**C. The API smoke test** — `scripts/api_smoke.sh`:

```bash
#!/usr/bin/env bash
# Nightly smoke test of the RetailCo API: start it, let Claude probe it read-only, write a report.
set -euo pipefail
mkdir -p reports
uvicorn retail_pipeline.api:app --port 8000 > reports/uvicorn.log 2>&1 &
API_PID=$!
trap 'kill $API_PID' EXIT
sleep 5                                   # give uvicorn time to start
claude -p "Smoke-test the RetailCo API at http://127.0.0.1:8000 with curl only.
Write reports/api_smoke.md with one PASS/FAIL line per check, quoting the response when it fails:
1. /health returns status ok.
2. /kpis revenue is within 1% of 5737254 EUR (the dashboard figure).
3. /kpis?segment=x%27%20or%20%271%27%3D%271 returns 0 orders.
4. /customers/C00918 contains no first_name, last_name or email.
5. /orders/O000012 has is_fully_paid true." \
  --permission-mode dontAsk \
  --allowedTools "Bash(curl -s http://127.0.0.1:8000/*)" "Edit(./reports/**)" \
  --output-format json > reports/api_smoke.json
```

Expected report:

| Check | Shipped API | After 3.2 (and the dbt rebuild of 3.1) |
| --- | --- | --- |
| 1 `/health` | PASS | PASS |
| 2 revenue | FAIL: 7,227,658.50, +26% | PASS: 5,737,254.16 |
| 3 injection | FAIL: 22,796 orders | PASS: 0 |
| 4 personal data | FAIL: name and email of C00918 | PASS |
| 5 O000012 | FAIL: paid 153.31 of 306.62 | PASS once `fct_orders` is rebuilt with the B4 fix |

How to read it:
- **`-p`** runs once and exits; **`dontAsk`** refuses anything not in the allowlist instead of waiting for a human; the only command allowed is `curl -s` on the local API, and `Edit(./reports/**)` lets it write only in `reports/`. Claude cannot touch the code or the warehouse.
- **The `trap`** stops uvicorn even if a step fails, so no orphan server is left running.
- **Why Claude, not a plain script?** For 5 fixed checks, `pytest` with `TestClient` (Exercise 3.2) is cheaper and fully deterministic, and should stay your CI gate. The `claude -p` version earns its place when the report must explain a failure in plain words for the team, or when the checks are written in English by someone who does not code. The hard-coded €5,737,254 is a shortcut: in a real project compare with the figure the dashboard computes that night.

Schedule it with cron, a CI job or Windows Task Scheduler.

**D. The dbt MCP server** — `/mcp` should show `dbt` connected. Expected matrix:

| Model | Tested columns | Untested columns |
| --- | --- | --- |
| `stg_orders` | `order_id` (unique, not_null), `status` (accepted_values) | `customer_id`, `order_ts`, `channel`, `currency`, `total_amount`, `updated_at` |
| `stg_customers` | `customer_id` (unique, not_null) | `first_name`, `last_name`, `email`, `city`, `segment`, `signup_date` |
| `stg_payments` | `payment_id` (unique, not_null), `order_id` (relationships) | `method`, `amount`, `paid_at` |
| `fct_orders` | `order_id` (unique, not_null) | all the others |

Compare with the same request without MCP (Claude reads the YAML files): same result here. On a small project the CLI and the files are enough; MCP pays off on large projects or with dbt Cloud metadata.

</details>

---

## 🚀 Bonus — Quality checks · data engineering

For those who finish early. Complete the 4 functions marked `TODO` in [`src/retail_pipeline/quality.py`](../src/retail_pipeline/quality.py) (`check_accepted_values`, `check_range`, `check_no_future_dates`, `check_referential_integrity`) with their unit tests, and add a dbt **singular test** `dbt_project/tests/assert_payments_reconcile_with_orders.sql` checking that the amount paid in `fct_orders` equals the sum of the raw payments. Source anomalies (negative amounts, future dates, empty emails) must be **flagged**, not deleted.

<details>
<summary><b>Solution — explained</b></summary>

Full files: `solutions/src/retail_pipeline/quality.py` and `solutions/dbt_project/tests/assert_payments_reconcile_with_orders.sql`. Each check returns a `CheckResult(name, passed, failing_rows)`, like the two existing ones, so the pipeline **logs** the anomalies and carries on: on the training data, `no_future_dates(order_ts)` reports 87 failing rows, and nothing is deleted.

The singular test returns a row only when something is wrong:

```sql
with fact as (select sum(paid_amount) as total from {{ ref('fct_orders') }}),
src  as (select sum(amount)      as total from {{ ref('stg_payments') }})
select fact.total as fact_total, src.total as source_total
from fact, src where abs(fact.total - src.total) > 0.01
```

It fails on the original `fct_orders` (fan-out: payments counted twice) and passes after the 3.1 fix. It protects the fix: anyone who reintroduces a fan-out gets a red build.

</details>

---

## Quiz — Half-day 3 (8 questions, 6 min)

[Quiz — Half-day 3 (Excel, sheet "Half-day 3")](../questionnaire/quizzes.xlsx)

[Answers, with explanations (Excel, sheet "Half-day 3")](../solutions/quiz-answers.xlsx)
