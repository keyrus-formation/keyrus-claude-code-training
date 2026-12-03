# HD3 — Make it reliable and equip it

Create a `fix/<your-name>` branch before you start.

Today: fix the pipeline's bugs (data engineering), test the dashboard (front-end), and train and test the churn model (data science). Then automate something. Each exercise ends with a solution: try first, then open it.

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
    select order_id, sum(amount) as paid_amount, count(*) as nb_payments
    from {{ ref('stg_payments') }} group by order_id
)
select o.*, coalesce(p.paid_amount, 0) as paid_amount, coalesce(p.nb_payments, 0) as nb_payments,
       coalesce(p.paid_amount, 0) >= o.total_amount as is_fully_paid
from orders o left join payments_per_order p on p.order_id = o.order_id
```

The tests (full file: `solutions/tests/test_regressions.py`): `parse_amount` on `'1 234,50'`, `'12 345 678,90'` and a non-breaking space; `clean_orders` keeps the latest version; 100 USD becomes €92; `build_order_facts` gives one row for an order with a split payment. 6 of them fail on the original code, all pass after the fixes. After the fix, `dbt build` is fully green.

Why these rules: a test that fails first proves it catches the bug; a `DISTINCT` would hide the duplicate rows but keep the wrong `paid_amount`; aggregating before the join fixes the cause.

Which bugs Claude finds alone: usually B4 (the dbt test is red) quickly; B1 and B3 thanks to the "Business pitfalls" in your `CLAUDE.md` from half-day 1; B2 is the one most often missed. **Business context is what lets the agent find business bugs.**

</details>

---

## Exercise 3.2 — Test the dashboard (25 min) · front-end

You can test a Streamlit app without a browser: `streamlit.testing.v1.AppTest` runs the script, then lets you read the KPIs and click the filters from pytest.

Ready-made prompt:

```text
Add tests/test_dashboard.py for app/dashboard.py with streamlit.testing.v1.AppTest.
Build a tiny DuckDB file in tmp_path with staging.stg_customers (C1 VIP, C2 B2C) and
staging.stg_orders: O1 C1 100 EUR delivered, O2 C2 100 USD delivered, O3 C2 999 EUR cancelled,
O4 C1 999 EUR delivered dated 2031-01-01. Point the app to it with
monkeypatch.setenv("DUCKDB_PATH", ...). Test that:
- revenue = 100 + 100 x 0.92 = 192 and orders = 2 (cancelled and future orders excluded);
- selecting segment VIP in the sidebar gives revenue 100;
- the app runs without exception.
Show me one test failing first by breaking the app on purpose (divide by the FX rate), then put it back.
```

Then: your team fixed the fan-out in 3.1. If your dashboard had read `fct_orders` in half-day 2, rerun it now (`streamlit run app/dashboard.py`): the revenue drops from 6,632,374 to 5,737,254 EUR.

<details>
<summary><b>Solution — explained</b></summary>

Full file: `solutions/tests/test_dashboard.py`. The pattern:

```python
def run(tmp_path, monkeypatch, **kw):
    db = tmp_path / "w.duckdb"
    make_db(db, **kw)                       # creates the 2 customers and 4 orders
    monkeypatch.setenv("DUCKDB_PATH", str(db))
    at = AppTest.from_file("app/dashboard.py", default_timeout=30).run()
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

Why it works:
- **A tiny database you built by hand**: you know the right answer (192) without trusting the code. Each row tests one rule: the USD row tests FX, the cancelled row the status filter, the 2031 row the future-date filter.
- **`DUCKDB_PATH`**: this is why the app reads its path from an environment variable. The test never touches the real warehouse.
- **Breaking it on purpose**: with a division, revenue becomes 100 + 100 / 0.92 = 208.70 and the test fails. A test you have never seen fail proves nothing.

The solution file also tests the "Customers at risk" section of the case study (half-day 4): no email column, and a clear message when the table does not exist yet.

</details>

---

## Exercise 3.3 — Train the churn model, without cheating (25 min) · data science

In half-day 2 you built `build_dataset(con, as_of)` and a baseline (AUC 0.64). Now: prove there is no leakage, then train a real model and test it **the way it will be used**: trained on the past, evaluated on a later date.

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

</details>

---

## Exercise 3.4 — Automate something (25 min) · common

Choose one. Each option has a ready answer below.

**A. A skill** `/explain-model <model>` in `.claude/skills/explain-model/SKILL.md` that documents a dbt model: grain, upstream/downstream lineage, tests, untested columns, and suggests missing tests. Test it on `fct_orders`.

**B. A `Stop` hook** that runs `pytest -q` at the end of each Claude response and, on failure, sends the failing tests back to Claude (exit code 2). What happens if the tests stay red? (The JSON received by the hook contains `stop_hook_active`.)

**C. A non-interactive script** `scripts/nightly_quality.sh` that calls `claude -p` in `dontAsk` mode with a tool allowlist to produce `reports/qualite.md` (a French file name from the sample project, kept as-is).

**D. The dbt MCP server.** Prerequisite: `uv` installed. Plug it in, then use it to produce the matrix "model → tests → untested columns":

```bash
claude mcp add dbt \
  -e DBT_PROJECT_DIR="$PWD/dbt_project" -e DBT_PATH="$(which dbt)" -e DBT_PROFILES_DIR="$PWD/dbt_project" \
  -- uvx dbt-mcp
```

<details>
<summary><b>Solution — explained</b></summary>

**A. The skill** — `.claude/skills/explain-model/SKILL.md`:

```markdown
---
name: explain-model
description: Documents a dbt model (grain, lineage, tests, untested columns) and suggests missing tests. Use when asked to explain or document a dbt model.
argument-hint: <model>
allowed-tools: Read, Grep, Glob
---
Document the dbt model `$ARGUMENTS`:
1. Read its SQL file and its YAML entry under dbt_project/models/.
2. Grain: one sentence ("one row per ..."). Check it against the joins: a join that can
   multiply rows breaks the grain.
3. Lineage: run `cd dbt_project && DBT_PROFILES_DIR=. dbt ls --select +$ARGUMENTS+ --resource-type model source`.
4. Tests: list the tests per column, then the columns with no test.
5. Suggest at most 3 missing tests, most important first, as ready-to-paste YAML.
Answer in a short Markdown report; do not edit any file.
```

On `fct_orders` a good report says: grain "one row per order" **but** the join on payments can break it; upstream `stg_orders`, `stg_payments`; tests only on `order_id`; suggested tests: `not_null` + `relationships` on `customer_id`, `accepted_values` on `status`. Why a skill: an occasional, multi-step procedure that the team reuses. The `description` is what makes Claude load it automatically.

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

The answer to the question: if the tests stay red, Claude would be sent back forever. `stop_hook_active` is `true` when Claude is already continuing because of a Stop hook; exiting 0 then gives it **one** retry, not an infinite loop.

**C. The nightly script** — `scripts/nightly_quality.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail
mkdir -p reports
claude -p "Run /data-quality-audit data/raw/orders.csv and write the report to reports/qualite.md" \
  --permission-mode dontAsk \
  --allowedTools "Read" "Grep" "Glob" "Edit(./reports/**)" "Bash(python *)" \
  --output-format json > reports/run.json
```

`-p` runs once and exits (no interactive session); `dontAsk` refuses anything not in the allowlist instead of waiting for a human; `Edit(./reports/**)` lets it write only in `reports/`. Schedule it with cron, a CI job or Windows Task Scheduler.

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

One answer per question. The trainer gives the answers at the end.

1. The team has two rules: (1) never run `DROP TABLE` on the warehouse; (2) prefer descriptive CTE names in dbt. Where should each rule live?
   A) Rule 1 in a hook that blocks the command; rule 2 in `CLAUDE.md`.
   B) Both in hooks, so all rules are enforced the same way.
   C) Both in `CLAUDE.md`, since Claude reads it at the start of every session.
   D) Rule 1 in `CLAUDE.md`, in capitals; rule 2 in a hook.

2. Claude must never delete files under `data/raw/`. Despite `CLAUDE.md`, it occasionally runs `rm` on a raw CSV. Which control **guarantees** the rule?
   A) A `PreToolUse` hook on Bash that blocks any `rm` targeting `data/raw/`.
   B) A `PostToolUse` hook that detects the deletion and restores the file from Git.
   C) A stronger `CLAUDE.md` rule, in capitals.
   D) A `Stop` hook that lists deleted files at the end of the session.

3. After every Python file Claude writes, the team wants `ruff` to run and any errors to be sent back to Claude so it fixes them. Which hook setup fits?
   A) A `SessionStart` hook that runs `ruff` on the whole repository.
   B) A line in `CLAUDE.md` asking Claude to run `ruff` after edits.
   C) A `PreToolUse` hook on Edit and Write that runs `ruff` before the change is applied.
   D) A `PostToolUse` hook on Edit and Write that runs `ruff` and returns the errors to Claude.

4. The team skill `/data-quality-audit` prints thousands of lines. After running it, the main session's context is nearly full. What should you change in the skill?
   A) Ask users to run `/clear` after the skill.
   B) Add `disable-model-invocation: true`, so it runs only when typed explicitly.
   C) Add `context: fork`, so it runs in a subagent and only its summary comes back.
   D) Move the skill from `.claude/skills/` to `~/.claude/skills/`.

5. The team builds a `dbt-model` skill that every consultant should use, and changes to it should be reviewed like code. Where should it live?
   A) In a shared drive folder linked from `CLAUDE.md`.
   B) In each consultant's `~/.claude/skills/dbt-model/`, installed by an onboarding script.
   C) In the repository's `.claude/skills/dbt-model/SKILL.md`, committed to Git.
   D) Pasted into the prompt of every session.

6. Two Snowflake MCP servers are connected, one for dev and one for production. Both expose a tool called `query_db`, and Claude sometimes queries production when asked about dev. What is the best fix?
   A) Ask everyone to always type "DEV" in capitals.
   B) Make the tools distinguishable (names, environment in the descriptions) and add a routing rule.
   C) Force every request to use the dev tool.
   D) Disconnect the production server and reconnect it only when someone needs it.

7. Exploring the repository, a main session spawns a subagent for every task, even to rename one variable in one file. Latency and cost have tripled. What rule should it follow?
   A) Never delegate edits; subagents should only read.
   B) Delegate only when the user explicitly asks for a subagent.
   C) Always delegate, since every subagent starts with a clean context.
   D) Delegate work that is large or needs focus or isolation; do trivial, single-file work directly.

8. `parse_amount` handles 96% of the amounts correctly overall, so the team wants to stop checking the pipeline's output. But on French-format amounts (`1 234,50`), which are about 30% of the rows, it does far worse. What should they do?
   A) Measure quality per amount format, and keep checking the weak format.
   B) Stop checking now and improve the function later.
   C) Raise the overall target to 98% and wait.
   D) Stop checking, since 96% is above the team's 95% target.
