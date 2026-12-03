# HD3 — Make it reliable and equip it

Create a `fix/<your-name>` branch before you start.

---

## Exercise 3.1 — The bug hunt (55 min)

> Message from management control: "Revenue in the `fct_orders` table is higher than in accounting,
> and yet some large B2B orders show no amount at all. The dollar amounts look odd too.
> And the return rate is much lower than what customer service sees."

The Python pipeline (`src/retail_pipeline/transform.py`) and the dbt model `fct_orders` contain **several bugs**.
All existing unit tests pass.

For **each** bug you find:
1. write (or have Claude write) a test that **fails** on the current code — show the failure;
2. find the root cause and fix it, with no unrelated changes;
3. verify: `pytest -q` and `dbt build`;
4. quantify the impact on the data (rows and euros affected);
5. commit separately: `fix(scope): description`.

Rules: you must not modify an existing test to make it pass, add a `DISTINCT` to hide a duplicate, or swallow an exception.

Keep this table up to date:

| # | File / function | Cause | Test added | Impact |
| --- | --- | --- | --- | --- |
| | | | | |

---

## Exercise 3.2 — Quality checks (25 min)

Steps 1 and 4 are for everyone; step 2–3 depends on the track you picked in Exercise 2.3.

1. Run `/data-quality-audit data/raw/orders.csv`. Compare with what you already know.
2. **Track A (data engineering)** — complete the 4 functions marked `TODO` in [`src/retail_pipeline/quality.py`](../src/retail_pipeline/quality.py), with their unit tests.
3. **Track A** — on the dbt side, add:
   - a `relationships` test from `fct_orders.customer_id` to `stg_customers`;
   - a **singular test** `dbt_project/tests/assert_payments_reconcile_with_orders.sql` that checks that the amount paid in `fct_orders` equals the sum of the raw payments.
4. Source anomalies (negative amounts, future dates, empty emails) must be **flagged**, not deleted. Where and how do you flag them?

**Track B (data science)** — instead of steps 2–3, test your Half-day 2 dataset. Ready-made prompt:

```text
Add pytest tests for src/retail_pipeline/churn_features.py, on a tiny in-memory DuckDB
fixture (3 customers, a handful of orders), never on data/retail.duckdb:
- a customer with no order in the 180 days before as_of is not in the dataset;
- a cancelled order after as_of does not count as activity: that customer has churned;
- recency_days is exact for one hand-computed customer;
- no leakage: adding an order after as_of changes the label only, never a feature.
Show me each test failing first by breaking the code on purpose, then put it back.
```

Then ask: "what would happen if the model is retrained every month, but the label window is still open?" (the last 90 days have no label yet).

**Track C (front-end app)** — instead of steps 2–3, test your dashboard with Streamlit's own test runner, with no browser. Ready-made prompt:

```text
Add pytest tests for app/dashboard.py with streamlit.testing.v1.AppTest.
Build a tiny DuckDB file in tmp_path (2 customers, 4 orders: one in EUR, one in USD,
one cancelled, one dated 2031) and point the app to it with monkeypatch.setenv("DUCKDB_PATH", ...).
Check: revenue = 100 EUR + 100 USD x 0.92 = 192, orders = 2, the segment filter
changes the KPIs, and no column named email is ever displayed.
```

If your HD2 app read `marts.fct_orders`, the revenue shows 6,632,374 instead of 5,737,254: once your team fixes the fan-out (Exercise 3.1), rerun the app and see it drop. Discuss: should a dashboard read a mart or staging?

---

## Exercise 3.3 — Plug in the dbt MCP server (15 min)

Prerequisite: `uv` installed.

```bash
claude mcp add dbt \
  -e DBT_PROJECT_DIR="$PWD/dbt_project" -e DBT_PATH="$(which dbt)" -e DBT_PROFILES_DIR="$PWD/dbt_project" \
  -- uvx dbt-mcp
```

1. In Claude Code, run `/mcp`: is the server connected? Which tools does it offer?
2. Using the MCP server, produce the matrix: model → tests → **untested** columns.
3. Compare with the same request made without MCP (`/mcp` to disable it): result, number of actions, consumption (`/usage`).

---

## Exercise 3.4 — Your own automation (15 min)

Choose one:

**A. A skill** `/explain-model <model>` in `.claude/skills/explain-model/SKILL.md` that documents a dbt model: grain, upstream/downstream lineage, tests, untested columns, and suggests the missing tests. Test it on `fct_orders` and `stg_orders`.

**B. A `Stop` hook** in `.claude/settings.json` that runs `pytest -q` at the end of each Claude response and, on failure, sends the failing tests back to it (exit code 2). Beware of infinite loops: what happens if the tests stay red? (The JSON received by the hook contains `stop_hook_active`.)

**C. A non-interactive script** `scripts/nightly_quality.sh` that calls `claude -p` in `dontAsk` mode with a tool allowlist to produce `reports/qualite.md` (a French file name from the sample project, kept as-is).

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
