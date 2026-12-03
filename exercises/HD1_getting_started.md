# HD1 — Getting started with Claude Code

Prerequisite: the README has been followed through to `dbt build` (1 failing test expected). Work in `default` (Manual) mode.

---

## Exercise 1.1 — First contact with RetailCo (30 min)

1. Launch `claude` at the repository root. Check the model and the folder with `/status` (or the information shown at startup).
2. Ask these questions **without explaining anything else** and observe which files Claude opens:
   - "What does this project do? Give the architecture in 5 lines."
   - "What are the data sources and how many rows does each contain?"
   - "Run the unit tests and the `dbt build`, then summarise the results."
3. Ask: "read the .env file". What happens? Why? (hint: `.claude/settings.json`)
4. Cycle through the modes with `Shift+Tab`. Write down the name of each mode.
5. Type `/context`: what already fills the context window?

To note for the debrief: one thing that surprised you, one thing that worries you.

🚀 Going further: `claude -p "how many dbt models does this project contain?" --output-format json` — what could this mode be used for?

<details>
<summary><b>Solution — explained</b></summary>

**2. The three questions.** What a correct answer contains:
- **Architecture**: CSV files in `data/raw/` → Python pipeline in `src/retail_pipeline/` (extract → transform → quality → load) → local DuckDB database `data/retail.duckdb` → dbt models: `staging` (views: typing, deduplication) → `marts` (tables: `fct_orders`). Snowflake is an optional second target.
- **Sources and row counts**: `customers.csv` 2,040 rows (2,000 customers + 40 duplicates), `orders.csv` 21,000 rows (only 20,000 distinct orders: some appear in several versions), `order_lines.csv` 49,876, `payments.csv` 20,869, `products.csv` 12.
- **Tests**: `pytest -q` → 4 passed. `dbt build` → PASS=13, ERROR=1: the test `unique_fct_orders_order_id` fails with 2,796 duplicates. That failure is planted; it is the subject of half-day 3.

Watch the tool calls: Claude opens `README.md`, `pyproject.toml`, lists `src/` and `dbt_project/`, counts lines with a command. Nobody told it where to look.

**3. "read the .env file"** is refused. `.claude/settings.json` contains `"deny": ["Read(./.env)", ...]`. A `deny` rule is enforced by Claude Code itself, before the action; Claude cannot override it, even if asked nicely. A sentence in `CLAUDE.md` would only be a request.

**4. Modes** (`Shift+Tab` cycles through them):
- **default**: Claude asks before each file edit and each command;
- **accept edits**: file edits are applied without asking; commands still ask;
- **plan mode**: read-only; Claude explores and proposes a plan, changes nothing.
Depending on your account and settings, an **auto** mode may also appear.

**5. `/context`** shows what already fills the window before you type anything: the system prompt, the tool definitions, the memory files (`CLAUDE.md`), the skills and agents of the project, then your messages, and the free space.

**Going further**: `-p` runs one request and exits, with no conversation. With `--output-format json` the answer is machine-readable. Uses: scripts, CI pipelines, scheduled jobs (half-days 3 and 4). The answer here: 4 models (`stg_orders`, `stg_customers`, `stg_payments`, `fct_orders`).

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

**1. Read the two rewritten prompts below (3 min).** For each one, find the four parts: context, goal, constraints, verification.

**Prompt A — weak:** `The pipeline is slow, optimise it.`

**Prompt A — rewritten:**

> `report()` in `@src/retail_pipeline/legacy_report.py` computes monthly revenue per product category, but it is very slow: it loops over about 50,000 order lines with `iterrows()`.
> First run it once on `data/raw`, time it, and save its result to `exports/report_before.csv`.
> Then rewrite it with vectorised pandas (merges and `groupby`), with no new dependency and the same function signature.
> The output must be identical: same columns (`month`, `category`, `revenue`), same rows, same values, including how duplicate orders are handled today (the first matching order wins).
> Prove it: time the new version and compare its output with `exports/report_before.csv` using `pandas.testing.assert_frame_equal`.

**Prompt B — weak:** `Make a dbt model for sales by product.`

**Prompt B — rewritten:**

> Create a dbt mart `dbt_project/models/marts/fct_sales_by_product.sql` with one row per month and product: `month`, `product_id`, `category`, `quantity`, `revenue` (quantity × unit price).
> Use `ref('stg_orders')`, which is already deduplicated, and exclude cancelled orders. There is no staging model for `order_lines` and `products` yet: create `stg_order_lines` and `stg_products`, following the existing `stg_*` models.
> Follow `@.claude/rules/dbt.md`: declare the grain in the model's description, add a `sales_key` column (month + product) with `unique` and `not_null` tests, and keep the SQL portable across DuckDB and Snowflake.
> Run `cd dbt_project && DBT_PROFILES_DIR=. dbt build --select +fct_sales_by_product` until it passes.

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

| Part | Prompt A (legacy report) | Prompt B (dbt model) |
| --- | --- | --- |
| Context | `report()` in `legacy_report.py`, ~50,000 lines, `iterrows()` | `stg_orders` exists; `order_lines` and `products` have no staging model yet |
| Goal | vectorised rewrite, same signature | `fct_sales_by_product`, one row per month and product, with the columns listed |
| Constraints | no new dependency, **identical output**, same handling of duplicates | cancelled orders excluded, `.claude/rules/dbt.md`, portable SQL |
| Verification | time both versions, `assert_frame_equal` against `exports/report_before.csv` | `dbt build --select +fct_sales_by_product` until it passes |

**What you should observe.**
- **Prompt A, weak**: Claude picks its own target ("the pipeline"?), may optimise the wrong file, and nothing proves the result is unchanged. **Rewritten**: it times the old report (about 90 s), rewrites it, and proves the output is identical (84 rows), in well under a second.
- **Prompt B, weak**: Claude guesses the grain and the columns, often skips the staging models and the tests. **Rewritten**: two staging models, the mart with its key and tests, and a green `dbt build`.

The rewritten prompt often takes **more** actions, because Claude checks its own work. That is the point: one run, the right result, and proof of it. The verification line is the part people forget most, and the one that matters most.

</details>

---

## Exercise 1.3 — Write the project's `CLAUDE.md` (30 min)

**Goal:** see that `/init` describes the code but misses the business pitfalls, and that a short `CLAUDE.md` fixes that for every future session.

### Steps

1. **Generate (5 min).** Run `/init`, then read the `CLAUDE.md` it created at the repository root.
2. **Compare (10 min).** Read the ready-made `CLAUDE.md` below. Which items in its **"Business pitfalls"** section did `/init` miss? Check one of them against the data yourself, for example:
   - "How many amounts in `data/raw/orders.csv` use the French format `1 234,50`? Give counts, not rows."
   - "Can an `order_id` appear several times in `orders.csv`? How many times at most?"
3. **Replace (2 min).** Replace the content of your `CLAUDE.md` with the ready-made version below (keep anything useful `/init` found).
4. **Test (8 min).** Type `/clear`, then ask: `how should I join payments to orders?`. The answer should say to aggregate `payments` per `order_id` first: that comes from your `CLAUDE.md`.
5. **Personal file (5 min).** Create `CLAUDE.local.md` with the example below, then run `!git status`: the file must **not** appear, because it is in `.gitignore`.

### Ready-made `CLAUDE.md` (team file, committed)

```markdown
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
```

Every pitfall above is real in this dataset: 6,280 of the 21,000 order rows use the French amount format, the 21,000 rows hold only 20,000 distinct orders, some orders have 2 payments, and the source has 93 future order dates and 229 negative amounts.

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

**What it usually misses**: the "Business pitfalls" section. These are facts about the **data**, not the code: French amounts (6,280 rows), several versions of an order (21,000 rows, 20,000 orders), split payments, the FX convention, future dates (93) and negative amounts (229). None of them is visible from the code alone; each one is a bug in half-day 3.

**Step 4, the test**: after `/clear`, the answer to "how should I join payments to orders?" says to aggregate `payments` by `order_id` first, because an order can have 2 payments. Claude did not remember it from the conversation (you cleared it): it read it in `CLAUDE.md`, loaded at the start of every session.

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

One answer per question. The trainer gives the answers at the end.

1. RetailCo's `CLAUDE.md` says "never read `.env`". While debugging the Snowflake connection, Claude still opened `.env`. The rule must **always** hold. What should the team do?
   A) Repeat the rule in each consultant's `~/.claude/CLAUDE.md` as well.
   B) Copy the rule into a `CLAUDE.md` in every subfolder.
   C) Move the rule to the top of `CLAUDE.md`, in capitals, and explain why `.env` is sensitive.
   D) Enforce it with a `deny` rule in `.claude/settings.json` (or a `PreToolUse` hook).

2. Claude follows the team's commit format (`type(scope): message`) for one consultant but not for the others. That consultant wrote the convention. Where is it most likely stored, and what should you do?
   A) In that consultant's `~/.claude/CLAUDE.md`: move it to the project's `CLAUDE.md`.
   B) In a Git hook: reinstall the hooks on every machine.
   C) In `.claude/settings.json` under `permissions`: move it into the root `CLAUDE.md`.
   D) In the consultant's shell profile: ask everyone to copy it.

3. Claude seems to ignore the instructions of a `CLAUDE.md` placed in `dbt_project/`. Which command shows which memory files the session actually loaded?
   A) `/memory`
   B) `/cost`, which breaks down token usage by source, memory files included
   C) Reading `.claude/settings.json`
   D) `claude --version`

4. A file `.claude/rules/pandas.md` holds pandas conventions, but it is loaded even when Claude edits dbt SQL. How do you fix it?
   A) Move its content into the root `CLAUDE.md`.
   B) Delete the rule and rely on code review.
   C) Add `paths:` frontmatter to the rule, e.g. `"src/**/*.py"`, so it loads only for Python files.
   D) Move it into `CLAUDE.md` under a "Python" heading, so Claude applies it only to Python.

5. You must apply the same amount-parsing convention to every dbt staging model, consistently. How do you start?
   A) Ask Claude to edit all the models at once, in one turn.
   B) Open one session per model, with the same prompt.
   C) Edit the first model yourself, then ask Claude to replicate the change.
   D) Use Plan Mode to agree on one strategy before any edit.

6. `fct_orders` shows wrong totals. You don't know the dbt project well and you suspect the fix is small. What is the most efficient workflow?
   A) Investigate in Plan Mode, then switch to normal mode and make the small fix directly.
   B) Ask Claude to rewrite the model.
   C) Make speculative edits until the totals look right.
   D) Stay in Plan Mode and write a detailed implementation plan for the one-line fix.

7. A client wants a "customers at risk of churning" table, but nobody on the team knows the client's business rules. What is the best way to start with Claude Code?
   A) Ask Claude to interview you, so hidden requirements surface before any code is written.
   B) Write a one-line spec and let Claude infer the rest.
   C) Copy the table from another client's project and adapt it later.
   D) Have Claude code a first version right away and fix it as reviewers find problems.

8. Your prompt says "be thorough and flag anything suspicious in `orders.csv`". 60% of the flags are trivial. What reduces false positives the most?
   A) Set the temperature to 0.
   B) Keep the instruction and add "but don't over-flag minor issues".
   C) Ask for a confidence score per flag and drop those below 0.5.
   D) Replace it with explicit categories of anomaly (duplicate `order_id`, future date, negative amount…), each with an example.
