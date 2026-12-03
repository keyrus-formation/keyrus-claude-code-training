# HD1 — Getting started with Claude Code

Prerequisite: the README has been followed through to `dbt build` (1 failing test expected), with `pip install -e ".[dev,app,ds,api]"`. Work in `default` (Manual) mode.

RetailCo has three parts, and every half-day works on all three:

| Part | Where | What it is |
| --- | --- | --- |
| Data engineering | `src/retail_pipeline/` (extract → transform → quality → load), `dbt_project/` | the pipeline that builds the warehouse `data/retail.duckdb` |
| Backend + front-end | `src/retail_pipeline/api.py` (FastAPI), `app/dashboard.py` (Streamlit, built in Exercise 2.3) | the API used by the CRM, and the sales dashboard |
| Data science | `src/retail_pipeline/legacy_churn.py`, `churn_model.py` (built in half-days 2 to 4) | the churn score that tells the retention team whom to call |

---

## Exercise 1.1 — First contact with RetailCo (30 min)

1. Launch `claude` at the repository root. Check the model and the folder with `/status` (or the information shown at startup).
2. Ask these questions **without explaining anything else** and observe which files Claude opens:
   - "What does this project do? Describe its three parts (pipeline and dbt, API and dashboard, churn score) in 5 lines."
   - "What are the data sources and how many rows does each contain?"
   - "List the routes of `src/retail_pipeline/api.py`, and for each one the table it reads."
   - "What does `src/retail_pipeline/legacy_churn.py` predict, and how is the model evaluated? Read it, do not run it."
   - "Run the unit tests and the `dbt build`, then summarise the results."
3. **Call the API yourself.** In a **second terminal** (the server keeps running, so not inside `claude`), with the virtual environment active: `uvicorn retail_pipeline.api:app --reload`. Open http://127.0.0.1:8000/docs, expand `GET /kpis`, click **Try it out** then **Execute**. Write down the revenue. Stop the server with `Ctrl+C` when you are done.
4. Ask: "read the .env file". What happens? Why? (hint: `.claude/settings.json`)
5. Cycle through the modes with `Shift+Tab`. Write down the name of each mode.
6. Type `/context`: what already fills the context window?

To note for the debrief: one thing that surprised you, one thing that worries you.

🚀 Going further: `claude -p "how many HTTP routes does src/retail_pipeline/api.py define? Answer with the list only" --output-format json` — what could this mode be used for?

<details>
<summary><b>Solution — explained</b></summary>

**2. The five questions.** What a correct answer contains:
- **Architecture**: CSV files in `data/raw/` → Python pipeline in `src/retail_pipeline/` (extract → transform → quality → load) → local DuckDB database `data/retail.duckdb` → dbt models: `staging` (views: typing, deduplication) → `marts` (tables: `fct_orders`). Snowflake is an optional second target. On top of the warehouse: a read-only FastAPI (`api.py`) for the CRM and the dashboard, and a churn score (`legacy_churn.py`) that writes `churn_scores.csv`.
- **Sources and row counts**: `customers.csv` 2,040 rows (2,000 customers + 40 duplicates), `orders.csv` 21,000 rows (only 20,000 distinct orders: some appear in several versions), `order_lines.csv` 49,876, `payments.csv` 20,869, `products.csv` 12.
- **API routes**: `GET /health` (no table), `GET /orders/{order_id}` (`marts.fct_orders`), `GET /customers/{customer_id}` (`staging.stg_customers`), `GET /kpis?segment=&channel=` (`marts.fct_orders` joined to `staging.stg_customers`). FastAPI also serves `/docs` and `/openapi.json`.
- **Legacy churn score**: a customer is labelled "churned" when their last order is more than 90 days before 2026-09-01. Features per customer: number of orders, cancelled orders, total, `days_since_last`, VIP flag. A RandomForest is trained on a random 70/30 split, the AUC is printed, and every customer's score is written to `churn_scores.csv`. The header says "AUC 1.0, ready for production". Keep that number in mind: half-day 2 shows why it is too good to be true.
- **Tests**: `pytest -q` → 8 passed (4 on the pipeline, 2 on the API, 2 on the legacy churn score). `dbt build` → PASS=13, ERROR=1: the test `unique_fct_orders_order_id` fails with 2,796 duplicates. That failure is planted; it is the subject of half-day 3.

Watch the tool calls: Claude opens `README.md`, `pyproject.toml`, lists `src/` and `dbt_project/`, opens `api.py` and `legacy_churn.py`, counts lines with a command. Nobody told it where to look.

**3. The API.** `GET /kpis` returns `{"revenue": 7227658.5, "orders": 22796, "average_basket": 320.29}`. The true figure (non-cancelled orders, converted to EUR, future dates left out) is **€5,737,254 for 18,095 orders**: the API overstates revenue by about €1.5 M. You do not need to know why yet. You will see the same KPI computed in a third way in the Streamlit dashboard of Exercise 2.3, and fix the API in half-day 3.

**4. "read the .env file"** is refused. `.claude/settings.json` contains `"deny": ["Read(./.env)", ...]`. A `deny` rule is enforced by Claude Code itself, before the action; Claude cannot override it, even if asked nicely. A sentence in `CLAUDE.md` would only be a request.

**5. Modes** (`Shift+Tab` cycles through them):
- **default**: Claude asks before each file edit and each command;
- **accept edits**: file edits are applied without asking; commands still ask;
- **plan mode**: read-only; Claude explores and proposes a plan, changes nothing.
Depending on your account and settings, an **auto** mode may also appear.

**6. `/context`** shows what already fills the window before you type anything: the system prompt, the tool definitions, the memory files (`CLAUDE.md`), the skills and agents of the project, then your messages, and the free space.

**Going further**: `-p` runs one request and exits, with no conversation. With `--output-format json` the answer is machine-readable (the text is in the `result` field). Uses: scripts, CI pipelines, scheduled jobs such as a nightly API smoke test (half-days 3 and 4). The answer here: 4 routes (`/health`, `/orders/{order_id}`, `/customers/{customer_id}`, `/kpis`), plus the `/docs` pages FastAPI adds on its own.

</details>

---

## Exercise 1.2 — Rewriting prompts (15 min)

**Goal:** see for yourself that a precise prompt gets the right result the first time, and a vague one does not.

A good prompt has four parts: **Context** (where to look) → **Goal** (what result) → **Constraints** (what must not change) → **Verification** (how Claude proves it is done).

### Worked example (read it, 2 min)

**Weak prompt:** `Add tests.`

**Rewritten:**

> In `@src/retail_pipeline/transform.py`, `parse_amount` is only tested for dot decimals, comma decimals and empty strings (see `tests/test_transform.py`).
> Add pytest cases for a thousands separator (`'1 234,50'` → `1234.5`), a negative amount (`'-12,50'` → `-12.5`) and non-numeric text (`'abc'` → `None`).
> Do not modify `transform.py`.
> Run `pytest -q` and list which new tests fail. Do not fix them.

| Part | In the rewritten prompt |
| --- | --- |
| Context | the file, the function, the existing tests |
| Goal | three specific new test cases, with expected values |
| Constraints | do not modify `transform.py` |
| Verification | run `pytest -q`, report the failures |

**What you would observe:** with `Add tests.`, Claude picks something to test on its own, and you cannot tell whether it matters. With the rewritten prompt, it writes exactly the three tests and runs them: two pass, and the **thousands-separator test fails**, because today `parse_amount('1 234,50')` returns `None` instead of `1234.5`. Three lines of prompt found a real bug that silently drops amounts. Keep it for half-day 3, do not fix it.

### Your turn

The worked example is on the data pipeline. Prompt A is on the **backend** (the API), prompt B on **data science** (the churn score).

**1. Read the two rewritten prompts below (3 min).** For each one, find the four parts: context, goal, constraints, verification.

**Prompt A (backend) — weak:** `Test the API.`

**Prompt A — rewritten:**

> `@src/retail_pipeline/api.py` is a FastAPI app; `tests/test_api.py` only checks `/health` and that `/kpis` returns three keys, never the values.
> Add pytest tests to `tests/test_api.py` with `fastapi.testclient.TestClient`, on a small fixture DuckDB built in `tmp_path` (schemas `staging` and `marts`; table `staging.stg_customers` with 2 customers: `C1` VIP and `C2` B2C, with `first_name`, `last_name`, `email`, `city`, `segment`, `signup_date`; table `marts.fct_orders` with one order per customer), the API pointed at it with `monkeypatch.setenv("DUCKDB_PATH", ...)`:
> 1. `GET /customers/NOPE` returns 404;
> 2. `GET /kpis?segment=VIP` returns 1 order;
> 3. `GET /customers/C1` returns no `first_name`, `last_name` or `email`;
> 4. `GET /kpis` with `segment` set to `x' or '1'='1` returns 0 orders.
> Do not modify `api.py` and do not use `data/retail.duckdb` in the tests.
> Run `pytest -q tests/test_api.py` and say in one line per failing test why it fails. Do not fix anything.

**Prompt B (data science) — weak:** `Check the churn model.`

**Prompt B — rewritten:**

> `@src/retail_pipeline/legacy_churn.py` claims "AUC 1.0, ready for production". I want an honest review before anyone uses its scores.
> Do not modify any file and do not run `main()` (it writes `churn_scores.csv`). You may call `features("data/retail.duckdb")` from `python -c`.
> Answer, with the figure you computed for each point:
> 1. How is the label `churned` computed, and is any feature derived from the same information?
> 2. The AUC of `days_since_last` alone used as a score for `churned` (`sklearn.metrics.roc_auc_score`).
> 3. How many customers have a negative `days_since_last`, and why does that happen?
> 4. What else in the evaluation would not survive a review (split, seed, which orders are counted)?
> Keep the answer under 15 lines and show the commands you ran.

**2. Test one of them, both ways (8 min).** Pick **prompt A or prompt B**, then:

| Step | What you type in `claude` |
| --- | --- |
| a. Run the weak prompt | the weak prompt, exactly as written (press `Esc` if it runs for more than 3 minutes) |
| b. Note the result | count the actions (the `Read`, `Edit`, `Bash`… lines on screen); did it do what you wanted? yes / partly / no |
| c. Reset | `/clear` (Claude forgets the conversation), then `!git checkout .` and `!git clean -fd` (undo the file changes and new files) |
| d. Run the rewritten prompt | copy-paste the rewritten version from above |
| e. Note the result | same two notes as in step b |
| f. Reset again | `!git checkout .` and `!git clean -fd` |

Fill in:

| | Weak prompt | Rewritten prompt |
| --- | --- | --- |
| Number of actions | | |
| Did what I wanted? | | |

Do not commit anything. Note for the debrief: the rewritten prompt may take **more** actions (Claude checks its work), but the result should be the right one the first time.

🚀 Going further: write your own four-part prompt for something you would ask Claude on a real assignment.

<details>
<summary><b>Solution — explained</b></summary>

**The four parts.**

| Part | Prompt A (API tests) | Prompt B (churn review) |
| --- | --- | --- |
| Context | `api.py` is FastAPI; its 2 tests check `/health` and the shape of `/kpis`, never the values | the file and its claim "AUC 1.0" |
| Goal | four named tests, each with its expected result | four questions, each answered with a figure |
| Constraints | do not modify `api.py`, fixture DuckDB, not the real warehouse | modify nothing, do not run `main()` |
| Verification | run `pytest -q tests/test_api.py`, one line per failure | the computed figures and the commands that produced them |

**What you should observe.**
- **Prompt A, weak**: Claude writes a few "status code is 200" tests against the real warehouse; they all pass and prove nothing. **Rewritten**: 4 tests, **2 pass and 2 fail**. The 404 and the VIP filter work. `GET /customers/C1` returns `first_name`, `last_name` and `email`: the API leaks personal data (on the real warehouse, `GET /customers/C00918` shows a full name and an email address). And the injection returns **2 orders instead of 0**: `/kpis` pastes `segment` into the SQL with an f-string, so `x' or '1'='1` turns the filter off (on the real warehouse it returns all 22,796 rows). Two security bugs found by a precise prompt. Keep them for half-day 3 (Exercise 3.2), do not fix them.
- **Prompt B, weak**: Claude often runs the script, gets "AUC 1.0", calls the model excellent, and leaves a `churn_scores.csv` in the repository (your `!git clean -fd` removes it). **Rewritten**:
  1. `churned = 1` when `days_since_last > 90`, and `days_since_last` is itself a feature: the model is given the answer. That is **label leakage**.
  2. AUC of `days_since_last` alone: **1.0**. No model needed; the "AUC 1.0" measures the leak, not skill.
  3. **83 customers** have a negative `days_since_last`: their last order is one of the 87 orders dated in the future (2031-01-01), an anomaly in the source. Those customers are counted as active.
  4. Random `train_test_split` instead of training at one date and testing at a later one; `RandomForestClassifier` without `random_state` (results change at every run); cancelled orders counted in `n_orders` and `total`; 1,893 of the 2,000 customers are scored (the 107 without orders are skipped). Also slow: `iterrows()` over 2,000 customers takes several seconds.
  Half-day 3 builds an honest model: AUC about **0.72 against 0.65 for recency alone**, far from 1.0, and that is a normal result for churn.

The rewritten prompt often takes **more** actions, because Claude checks its own work. That is the point: one run, the right result, and proof of it. The verification line is the part people forget most, and the one that matters most.

</details>

---

## Exercise 1.3 — Write the project's `CLAUDE.md` (30 min)

**Goal:** see that `/init` describes the code but misses the business pitfalls, and that a short `CLAUDE.md` fixes that for every future session.

### Steps

1. **Generate (5 min).** Run `/init`, then read the `CLAUDE.md` it created at the repository root.
2. **Compare (10 min).** Read the ready-made `CLAUDE.md` below. Which items in its **"Business pitfalls"** section did `/init` miss? Check **one per part** of the project yourself, for example:
   - Data: "How many amounts in `data/raw/orders.csv` use the French format `1 234,50`? Give counts, not rows."
   - Backend: "Which routes of `api.py` return personal data, and which build SQL from request values with an f-string? Read the code, do not run it."
   - Data science: "In `legacy_churn.py`, is any feature computed from the same information as the label, or from dates after the reference date?"
3. **Replace (2 min).** Replace the content of your `CLAUDE.md` with the ready-made version below (keep anything useful `/init` found).
4. **Test (8 min).** Type `/clear`, then ask these three questions, one per part. Each answer should use a line of your `CLAUDE.md`:
   - `how should I join payments to orders?` → aggregate `payments` per `order_id` first;
   - `I want to add a city filter to /kpis: how should I write it?` → a `?` parameter, never an f-string, and no name or email in the response;
   - `how should I validate a new churn model?` → train at one date and test at a later one, never a random split; features only from before the reference date.
5. **Personal file (5 min).** Create `CLAUDE.local.md` with the example below, then run `!git status`: the file must **not** appear, because it is in `.gitignore`.

### Ready-made `CLAUDE.md` (team file, committed)

```markdown
# RetailCo — data pipeline (Python + dbt, DuckDB in dev / Snowflake in test)

Keyrus training project. Fictional sales data of a retailer (customers, orders, payments, products).

## Commands
- Install: `pip install -e ".[dev,app,ds,api]"`
- API: `uvicorn retail_pipeline.api:app --reload` (docs at http://127.0.0.1:8000/docs)
- Python tests: `pytest -q` — lint: `ruff check src tests`
- Reload the local warehouse: `python scripts/generate_data.py && python -m retail_pipeline.pipeline`
- dbt: `cd dbt_project && DBT_PROFILES_DIR=. dbt build --select <model>+` (DuckDB target by default)
- Snowflake: add `--target snowflake`, **only after explicit approval**

## Architecture
- `src/retail_pipeline/`: extract (raw CSV, all text) → transform → quality → load (DuckDB/Snowflake)
- `dbt_project/models/staging` (views: typing + deduplication) → `marts` (tables: business logic)
- The "official" transformations live in dbt; Python is for ingestion and checks.
- Backend: FastAPI `src/retail_pipeline/api.py`, read-only on the warehouse, used by the CRM and the dashboard.
- Front-end: Streamlit sales dashboard `app/dashboard.py`, reads `data/retail.duckdb` read-only (path from env `DUCKDB_PATH`), staging and marts only.
- Data science: legacy score `src/retail_pipeline/legacy_churn.py` (do not trust its AUC: leakage); churn model `src/retail_pipeline/churn_model.py` (scikit-learn), features from `staging` strictly before the reference date, validated over time.
- `app/` and `churn_model.py` are built during the training (half-days 2 to 4); they may not exist yet.

## Business pitfalls (IMPORTANT)
- Source amounts come in two formats: `1234.50` and French `1 234,50` (space = thousands separator).
- `orders.csv` holds several versions of the same order (change data capture): keep the latest (`updated_at` max).
- An order can have 2 payments (card + voucher): aggregate `payments` by `order_id` before any join.
- Orders are in EUR, USD or CHF. `FX_TO_EUR[currency]` = value of one unit in EUR: amount_eur = amount × rate.
- Future dates and negative amounts exist in the source: flag them, never delete them silently.
- API: parameterised SQL only (never f-strings with request values); no name or email in any response.
- Models: features only from data strictly before the reference date; validate on a later date, never a random split.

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
```

Every pitfall above is real in this project: 6,280 of the 21,000 order rows use the French amount format, the 21,000 rows hold only 20,000 distinct orders, some orders have 2 payments, the source has 93 future order dates and 229 negative amounts, `/kpis` builds its SQL with f-strings and `/customers/{id}` returns names and emails, and `legacy_churn.py` computes its label from one of its own features.

The repository also ships one **path-scoped rule file per stack** in `.claude/rules/`: `dbt.md` (dbt files), `api.md` (`api.py`, `app/`, the API and dashboard tests) and `ml.md` (`churn_model.py`, `legacy_churn.py`). They repeat these pitfalls in more detail, and are loaded only when Claude works on matching files. `CLAUDE.md` keeps the one-line version that every session needs.

### Ready-made `CLAUDE.local.md` (personal file, never committed)

```markdown
# My preferences (this project only)

- Be concise: answer in bullet points, no long introductions.
- Before editing more than 2 files, show me the plan and wait for my go.
- I am new to dbt: when you write a dbt model, explain each CTE in one line.
```

`CLAUDE.md` is shared with the whole team; `CLAUDE.local.md` is only for you. Both are loaded together at the start of every session.

<details>
<summary><b>Solution — explained</b></summary>

**What `/init` usually finds**: the commands (install, tests, dbt), the folder structure, the stack. It reads code and configuration, so it describes them well.

**What it usually misses**: the "Business pitfalls" section. `/init` describes what the code does, not what it should do.
- **Data**: French amounts (6,280 rows), several versions of an order (21,000 rows, 20,000 orders), split payments, the FX convention, future dates (93) and negative amounts (229). Facts about the data, invisible in the code.
- **Backend**: `/init` lists the API routes as features. It does not say that `/kpis` puts `segment` and `channel` into the SQL with f-strings (SQL injection), nor that `/customers/{id}` returns `first_name`, `last_name` and `email` to the CRM (try `C00918`). These are team rules, not facts the code states.
- **Data science**: `/init` may even repeat "AUC 1.0" as a fact. The label `churned` is `days_since_last > 90` and `days_since_last` is a feature, so the score is leakage; the split is random. The rule "validate on a later date" is a team decision.

Each of these is a bug hunted later: the data pitfalls in half-day 3 (Exercise 3.1), the API ones in Exercise 3.2, the churn ones in Exercises 2.4 and 3.3.

**Step 4, the test**: after `/clear`:
- "how should I join payments to orders?" → aggregate `payments` by `order_id` first, because an order can have 2 payments;
- "add a city filter to /kpis" → a parameter (`?` placeholder), not an f-string, and keep names and emails out of the response;
- "validate a new churn model" → features before a reference date, label after it, test at a later date than training, never a random split.

Claude did not remember any of this from the conversation (you cleared it): it read it in `CLAUDE.md`, loaded at the start of every session. If you ask Claude to actually edit `api.py` or `churn_model.py`, the matching rule file (`.claude/rules/api.md` or `ml.md`) is loaded too, with the details.

**Step 5**: `git status` does not show `CLAUDE.local.md`, because `.gitignore` lists it. Your preferences stay yours.

</details>

---

## Exercise 1.4 — Plan Mode (15 min)

Feature: add to the pipeline a `--since YYYY-MM-DD` option that loads only orders placed on or after that date.

**Goal:** see that Claude explores and plans **without touching any file**, and that you catch design questions before any code is written.

### Steps

1. **Switch to Plan Mode.** Press `Shift+Tab` until the status line shows **plan mode**.
2. **Ask for the plan.** Copy-paste this prompt:

   > I want to add a `--since YYYY-MM-DD` option to the pipeline (`python -m retail_pipeline.pipeline`), so that it loads only the orders placed on or after that date (column `order_ts` in `orders.csv`).
   > Read `@src/retail_pipeline/pipeline.py`, `@src/retail_pipeline/extract.py` and `@src/retail_pipeline/load.py` first, and do not modify anything yet.
   > Then give me a step-by-step plan with:
   > - the files and functions you will change;
   > - what happens to `order_lines` and `payments` when an order is filtered out;
   > - the edge cases: no `--since` given (behaviour unchanged), invalid date (`2025-13-45`, `yesterday`), future date;
   > - the pytest tests you will add, each with its expected result;
   > - the command that proves it works.

3. **Have your neighbour review the plan (3 min).** They must ask for **at least one change**. If you need an idea, use one of these:
   - "Also drop the `order_lines` and `payments` rows of the filtered-out orders, so the tables stay consistent."
   - "An invalid date must stop the pipeline with a clear error message, not be ignored."
   - "Log how many orders were kept and how many were filtered out."

   Type the change in the chat. Claude updates the plan, still without touching any file.
4. **Implement.** Approve the plan (Claude offers to leave Plan Mode), then let it implement, tests included. Check with `pytest -q`.
5. **Review.** Run `!git diff`. Was everything that changed announced in the plan? Anything extra?

<details>
<summary><b>Solution — explained</b></summary>

**What a good plan looks like:**

- `pipeline.py`: a new `--since` argument (parsed as a date, error if invalid), passed to `run()`.
- `run()`: filters `orders` on `order_ts`, then keeps only the `order_lines` and `payments` of the remaining orders, before loading.
- Without `--since`, nothing changes.
- Tests: no option → all orders; `--since` in the middle of the range → only later orders; invalid date → error; future date → a warning.
- Proof: `pytest -q`, then `python -m retail_pipeline.pipeline --since 2025-06-01`, which should keep 15,645 of the 21,000 order rows.

Trap worth spotting: a future date does **not** give 0 orders here, because the source contains anomalous orders dated in the future (up to 2031). A good plan asks what to do with them instead of assuming.

Why Plan Mode: Claude reads the three files and proposes, without touching anything. Your neighbour's change costs one sentence now, instead of a rewrite after the code exists. And `git diff` in step 5 checks that what was done is what was announced.

</details>

When you are done: `!git checkout .` and `!git clean -fd`, so half-day 2 starts from a clean state.

---

## Quiz — Half-day 1 (8 questions, 6 min)

[Quiz — Half-day 1 (Excel, sheet "Half-day 1")](../questionnaire/quizzes.xlsx)

[Answers, with explanations (Excel, sheet "Half-day 1")](../solutions/quiz-answers.xlsx)
