# Half-day 3 — Make it reliable and equip it

*The session start time is up to the organiser. Timings below are offsets from the start of the 4-hour session (0:00 to 4:00).*

**Themes covered**: 5. Testing, debugging & quality · 6. Integrations and automation
**Participant exercises**: [`exercises/HD3_testing_debugging_integrations.md`](../exercises/HD3_testing_debugging_integrations.md)

| Start | Duration | Sequence | Format |
| --- | --- | --- | --- |
| 0:00 | 20 min | 5.1 Testing with an agent: "test first" | Talk |
| 0:20 | 35 min | **Exercise 3.1** — The 4-bug hunt · data engineering | Individual, group debrief |
| 0:55 | 15 min | 5.2 Data quality and validating generated code | Talk |
| 1:10 | 25 min | **Exercise 3.2** — Test the API and the dashboard without a browser · backend + front-end | Hands-on |
| 1:35 | 25 min | **Exercise 3.3** — Train the churn model, without cheating · data science | Hands-on |
| 2:00 | 15 min | Break | |
| 2:15 | 25 min | 6.1 Extending Claude Code: the toolbox | Talk |
| 2:40 | 20 min | 6.2 MCP and connections to Data tools | Demo |
| 3:00 | 40 min | 6.3 Skills, hooks, automation + **Exercise 3.4** · common (A data science, B generic, C backend, D data engineering) | Demo + hands-on |
| 3:40 | 20 min | Quiz, wrap-up and preparation for HD4 | Individual + discussion |

### Balance of the three topics

Each part of RetailCo gets one test-first exercise of the same weight, and the talks rotate their examples across the three.

| Topic | Exercise | Talk examples and demos |
| --- | --- | --- |
| Data engineering (pipeline, dbt) | 3.1 bug hunt (35 min) | edge cases (French amounts), two kinds of tests (`parse_amount`), source anomalies, dbt MCP demo (6.2), skills demo (`/dbt-model`, `/data-quality-audit`), 3.4 D |
| Backend + front-end (API, dashboard) | 3.2 API and dashboard tests (25 min) | "test first" worked example (SQL injection in `/kpis`), reconcile the API with the dashboard, nightly API smoke test (`claude -p`), 3.4 C |
| Data science (churn model) | 3.3 churn model (25 min) | debugging in 4 steps (the legacy "AUC 1.0"), a model tested on a later date, weekly churn report (`claude -p`), 3.4 A |

Approximate minutes dedicated to one topic: data engineering 52 (3.1, the dbt MCP demo, the skills demo), data science 30 (3.3 and the debugging example), backend + front-end 30 (3.2 and the "test first" example); common 113 (ground rules, 5.2 with one example per part, toolbox, MCP scopes and cautions, hooks, `claude -p`, Exercise 3.4 where each participant picks A data science, B generic, C backend or D data engineering, wrap-up); break 15. Data engineering keeps a little more because the 6.2 MCP demo and the shipped skills are dbt ones.

---

## 0:00 — 5.1 Testing with an agent (20 min)

### Key messages

Recall the question left at the end of HD2: **the suite is green (`pytest -q`: 8 passed: 4 pipeline tests, 2 API tests, 2 legacy churn tests), and yet all three parts of RetailCo are wrong** (slide "A green test suite only proves what it tests"):

| Part | What the green suite does not see |
| --- | --- |
| Pipeline + dbt | 4 bugs; `fct_orders` inflated by about €901k (Exercise 3.1) |
| API | `GET /kpis` returns €7,227,658.50 and 22,796 orders; the truth is €5,737,254 and 18,095; the segment filter is injectable; `/customers` leaks emails (Exercise 3.2) |
| Churn | `legacy_churn.py` reports AUC 1.0: the label is computed from one of its features (Exercise 3.3) |

A green suite only proves what it tests. And an agent that writes code *and* its tests can write tests that validate its own mistakes.

Ground rules with Claude Code:

1. **Test first (TDD — Test-Driven Development)**: "write a test that reproduces the bug, show me it fails, *then* fix it". A test that has never failed has proven nothing.
2. **Edge cases come from you**, one list per part. Pipeline: French formats (`'1 234,50'`), empty values, duplicates, currencies, split payments. API: a quote in a filter, an unknown id, a customer with personal data. Model: an order after the reference date, a 2031 order, a cancelled last order. Claude suggests some, you complete them with business knowledge.
3. **Never let a test be modified just to make it pass** unless you decide so explicitly. Put it in `CLAUDE.md`: "never modify an existing test to make it pass; flag it instead".
4. **Forbid workaround behaviours**: `try/except: pass`, silent `errors="coerce"`, a `DISTINCT` that hides a wrong join, SQL built with f-strings from request values.
5. **Review the diff**: human review remains the last line of defence. For a fresh pair of eyes, delegate the review to a subagent that has not seen the conversation (the repo provides one: `data-reviewer`).

### Worked example of "test first": the API (backend)

The slide "Test first" runs the loop on `GET /kpis`, the same loop participants run in Exercise 3.2:
1. **Write the test**: `TestClient` calls `/kpis?segment=x' or '1'='1` and expects 0 orders.
2. **See it fail**: the shipped `api.py` pastes the segment into the SQL with an f-string; the `or` is always true and it counts all 22,796 rows of `fct_orders`.
3. **Fix the cause**: bound `?` parameters, not a blacklist of quotes.
4. **See it pass**: the whole suite is green and the legitimate filter still works (`segment=VIP`).

### Debugging in 4 steps, on a data-science bug

| Step | Typical prompt | On the legacy churn score |
| --- | --- | --- |
| Reproduce | "here is the symptom: … Write the smallest script or test that reproduces it" | `legacy_churn.py` gives AUC 1.0 with any random seed |
| Locate | "find the root cause, not the symptom; explain it before proposing a fix" | `churned = days_since_last > 90` and `days_since_last` is a feature: label leakage (also: random split, cancelled and 2031 orders) |
| Fix | "fix only the cause, with no unrelated changes" | features strictly before `as_of`, label on the 90 days after (`build_dataset` of HD2) |
| Prove | "the reproduction test passes, the whole suite passes, and here is the quantified impact" | trained at 2025-12-01, tested at 2026-03-01: AUC 0.72 vs 0.65 for recency alone |

Provide the raw material, never a paraphrase: the full `dbt build` output and a sample of rows (pipeline); the full stack trace and the exact request URL (API); the printed metrics, dates and split (model). "The KPIs are off" is a feeling; "`/kpis` returns 7,227,658.50 and the dashboard 5,737,254" is a symptom.

---

## 0:20 — Exercise 3.1: the 4-bug hunt (35 min) · data engineering

Brief: the business reports that "revenue doesn't match accounting". Participants have Claude Code, the failing `dbt build` and their `CLAUDE.md`.
For each bug found: a failing test, the fix, the quantified impact.

### The 4 bugs (trainer sheet, do not hand out)

| # | Where | Bug | Impact on the training dataset | Observable symptom |
| --- | --- | --- | --- | --- |
| B1 | `transform.parse_amount` | `'1 234,50'` → the thousands separator (space) is not removed → `ValueError` swallowed → `None` | **366 orders** without an amount, ≈ **€572k** of revenue ignored | Amounts ≥ €1,000 in French format disappear |
| B2 | `transform.clean_orders` | Ascending sort + `keep="first"` → keeps the **oldest** version of the order | **1,000 orders** with a stale status (returns not seen) | Return rate underestimated |
| B3 | `transform.clean_orders` | Division by the rate instead of multiplication (`FX_TO_EUR` = value of one unit in EUR) | **4,058 orders** in USD/CHF wrongly converted | 100 USD → €108.70 instead of €92 |
| B4 | `fct_orders.sql` and `build_order_facts` | Direct join on `payments` (2 payments for some orders) → *fan-out* | **2,796 duplicate rows** in `fct_orders`, revenue inflated by ≈ **€901k** | dbt test `unique_fct_orders_order_id` fails |

Progressive hints if a participant is stuck (every 7–8 minutes; they are also in the sheet):
1. "Compare `count(*)` and `count(distinct order_id)` in `fct_orders`."
2. "How many non-empty amounts become `None` after `parse_amount`?"
3. "Take an order that appears twice in `orders.csv`: which status does the pipeline keep?"
4. "100 USD, how much is that in euros?"

### Debrief (5 min)

- How many bugs were found? Which one did Claude find spontaneously, which one thanks to a business question? (Usually B4 is found quickly thanks to the failing dbt test; B1 and B3 thanks to the `CLAUDE.md` enriched in HD1; B2 is the one most often missed.)
- Show that the pitfalls in the model-answer `CLAUDE.md` match the bugs exactly: **business context is what lets the agent find business bugs**.
- Solutions: [`solutions/src/retail_pipeline/transform.py`](../solutions/src/retail_pipeline/transform.py), [`solutions/tests/test_regressions.py`](../solutions/tests/test_regressions.py) (9 tests, 6 of which fail on the original code), [`solutions/dbt_project/models/marts/fct_orders.sql`](../solutions/dbt_project/models/marts/fct_orders.sql).

---

## 0:55 — 5.2 Data quality and validating generated code (15 min)

### Two kinds of tests, two moments

| | Unit tests (pytest) | Data tests (dbt tests, Python checks) |
| --- | --- | --- |
| Verify | That the **code** does what is expected on constructed cases | That the **data** respects the rules on every run |
| Examples | `parse_amount('1 234,50') == 1234.5`; `GET /kpis` on a 4-order fixture returns 192 (`TestClient`); the dashboard shows 192 (`AppTest`) | `unique`, `not_null`, `accepted_values`, `relationships`, payments/orders reconciliation; for a model: AUC on a later date above a simple baseline |
| When | On every change (CI) | On every load (pipeline, `dbt build`), on every retrain |

Checks that detect anomalies **in the source** (to be flagged, not silently fixed): 209 negative amounts, 87 orders dated 2031, 212 empty amounts, 2% duplicate customers, upper-case emails. A source anomaly reaches every consumer: the shipped `/kpis` counts the 2031 orders, and `legacy_churn.py` gives 83 customers a negative `days_since_last`.

### Validating generated code: the checklist

1. Existing tests pass, **and** a new test covers the change.
2. The diff touches only what was requested.
3. Key figures are reconciled with an independent source: row counts and checksums against the raw files (pipeline); `/kpis` equal to the dashboard, €5,737,254 and 18,095 orders (API); the model's AUC against the recency baseline (data science).
4. No silent behaviour added (swallowed exception, masking default value, f-string SQL).
5. Human review, ideally supported by an independent review (`data-reviewer` subagent, see HD4).

---

## 1:10 — Exercise 3.2: test the API and the dashboard without a browser (25 min) · backend + front-end

The API (`src/retail_pipeline/api.py`, FastAPI) and the HD2 dashboard (`app/dashboard.py`, Streamlit) read the same warehouse and disagree (participants wrote the gap in `docs/BACKLOG.md` in Exercise 2.3). One tiny DuckDB file built in the test, pointed to with `DUCKDB_PATH`: 2 customers (C1 VIP, C2 B2C, with names and emails), 4 orders (EUR, USD, cancelled, dated 2031), and a one-row `marts.fct_orders` so the shipped API runs.

- **Step 1, the API (15 min)**, with FastAPI's `TestClient`: `/kpis` = revenue **192** (100 + 100 × 0.92), **2** orders, basket **96**; `segment=VIP` → **100**; `segment=x' or '1'='1` → **0** orders; `/customers/C1` without `first_name`, `last_name`, `email`; unknown order → 404. On the shipped `api.py`, **3 of the 5 fail** (KPIs give 100 and 1 order; the injection returns the row; the email is returned); the VIP filter and the 404 pass and act as guards. Then fix `api.py`: bound parameters, `stg_orders` + FX + no cancelled or future orders, explicit columns.
- **Step 2, the dashboard (10 min)**, with `streamlit.testing.v1.AppTest` on the same rows: 192, 2 orders, VIP 100. Fail first by dividing by the FX rate (208.70).

### Debrief on the real warehouse (last 3 min, slide "Debrief 3.2")

| Request | Shipped API | Fixed API |
| --- | --- | --- |
| `GET /kpis` | €7,227,658.50 · 22,796 orders · basket 320.29 | €5,737,254.16 · 18,095 · 317.06 (= the dashboard) |
| `GET /kpis?segment=VIP` | €3,431,202.50 | €2,740,318.06 |
| `GET /kpis?segment=x' or '1'='1` | 22,796 orders | 0 |
| `GET /customers/C00918` | first name, last name, email | `customer_id`, `city`, `segment`, `signup_date` |
| `GET /orders/O000012` | paid 153.31 of 306.62, not fully paid | same: fixed only by rebuilding `fct_orders` with the 3.1 fix (then 306.62, fully paid) |

### Trainer notes

- Make everyone show the **red** first: commit the tests (`test(api): ...`) before the fix (`fix(api): ...`). HD4 starts from this fix for its "from a fix to a reviewed PR" demo.
- `/orders/O000012` is the bridge with 3.1: the API cannot fix a fan-out that lives in the dbt model (two rows, `fetchone()` hides the second). Fix the cause where it lives.
- If someone rebuilt `fct_orders` in 3.1 before 3.2, the shipped `/kpis` shows €6,326,247.88 and 20,000 orders instead of 7.2 M: still wrong (no FX, cancelled and future orders counted), the tests still fail.
- Key message: the test database is written by hand, so the right answer is known **without trusting the code**; and one fixture for both front doors means the API and the dashboard cannot drift apart again.
- Solution, explained in the sheet: [`solutions/tests/test_api.py`](../solutions/tests/test_api.py), [`solutions/src/retail_pipeline/api.py`](../solutions/src/retail_pipeline/api.py), [`solutions/tests/test_dashboard.py`](../solutions/tests/test_dashboard.py).

---

## 1:35 — Exercise 3.3: train the churn model, without cheating (25 min) · data science

Everyone adds the leakage test, then trains and evaluates the model **over time**: trained at 2025-12-01, tested at 2026-03-01. Then a 5-line comparison with `legacy_churn.py` and its "AUC 1.0".

### Trainer notes

- Reference: **test AUC 0.72** for the model, **0.65** for recency alone; 1,504 customers, 33.8% churn at 2026-03-01.
- The leakage test is the data-science version of "test first": inserting an order after `as_of` must change the label only. The classic error is `<=` instead of `<` on `as_of`.
- If someone proposes a random train/test split, ask: "will the model be used on the past or on the future?"
- Contrast with the legacy score: 1.0 with any seed, because the label is `days_since_last > 90` and `days_since_last` is a feature. Even without that column a random split gives about 0.76, because `n_orders` and `total` see the label period. 0.72 looks worse and is the only figure you can trust.
- Solution, explained in the sheet: [`solutions/src/retail_pipeline/churn_model.py`](../solutions/src/retail_pipeline/churn_model.py) (`train`, `evaluate`) and [`solutions/tests/test_churn_model.py`](../solutions/tests/test_churn_model.py).

### Bonus for fast finishers: quality checks

The former Exercise 3.2, now a bonus with its solution in the sheet: the 4 `TODO` functions of `quality.py` and the singular test reconciling payments with orders ([`solutions/src/retail_pipeline/quality.py`](../solutions/src/retail_pipeline/quality.py), [`solutions/dbt_project/tests/assert_payments_reconcile_with_orders.sql`](../solutions/dbt_project/tests/assert_payments_reconcile_with_orders.sql)).

---

## 2:15 — 6.1 Extending Claude Code: the toolbox (25 min)

| Building block | What it is | Loaded when | RetailCo example |
| --- | --- | --- | --- |
| `CLAUDE.md` / rules | Permanent instructions | Always (rules: depending on the files) | Pipeline pitfalls; "no personal data out of the API, parameterised SQL"; "time-based validation only" |
| **Skill** | Reusable procedure (`.claude/skills/<name>/SKILL.md` + supporting files), invoked with `/name` or loaded automatically when its description matches | On demand | `/dbt-model`, `/sql-review`, `/data-quality-audit`; `/model-card` for a model (Exercise 3.4 A) |
| **Subagent** | Specialised assistant with its own context, tools and model (`.claude/agents/<name>.md`) | When Claude delegates or when asked | `data-reviewer` (read-only, Sonnet), e.g. on the API fix |
| **Hook** | Shell command run **deterministically** at a point in the cycle (before/after a tool, end of task…) | On every event | `ruff` formatting of `api.py`, `churn_model.py` and the pipeline; blocking secrets and destructive SQL on the warehouse |
| **MCP** (Model Context Protocol) | Standard protocol to plug in external tools (databases, dbt, Jira, GitHub…) | Tools loaded on demand | dbt MCP server, Snowflake-managed MCP server |
| **Plugin** | Package bundling skills, agents, hooks, MCP so they can be shared | At install time | Future "Keyrus Data plugin" |
| **Headless mode** (`claude -p`) | Claude Code on the command line, non-interactive | Scripts, CI, scheduled tasks | Nightly quality report, API smoke test, weekly churn report |

Rule of thumb:
- **an instruction to follow most of the time** → `CLAUDE.md`;
- **an occasional multi-step procedure** → skill;
- **a rule that must apply 100% of the time** → hook or `deny` permission;
- **verbose work or work needing fresh eyes** → subagent;
- **an external system** → MCP… or simply its CLI (`gh`, `snow`, `dbt`), often more context-efficient.

The old custom commands (`.claude/commands/*.md`) still work and are now merged with skills.

---

## 2:40 — 6.2 MCP and Data tools (20 min)

### Demo: plugging in the dbt MCP server

The official dbt Labs MCP server (`dbt-mcp`) runs locally with `uvx` and exposes, among other things, model discovery, lineage and dbt command execution.

```bash
claude mcp add dbt \
  -e DBT_PROJECT_DIR="$PWD/dbt_project" -e DBT_PATH="$(which dbt)" -e DBT_PROFILES_DIR="$PWD/dbt_project" \
  -- uvx dbt-mcp
claude mcp list
```

In Claude Code: `/mcp` to see the server status. Then:

```text
with the dbt MCP server, list the models that depend on stg_orders and their tests
```

Installation scopes: `local` (default, only you, this project), `project` (committed `.mcp.json` file, shared with the team — each member approves the server on first use), `user` (all your projects). Configuration template: [`.mcp.json.example`](../.mcp.json.example) (`${VARIABLES}` are read from the environment: no secret in the file).

### Snowflake

Snowflake offers a **managed MCP server** (a `MCP SERVER` object created in the account) that exposes Cortex Analyst, Cortex Search, Cortex agents and SQL execution, with Snowflake's role-based access control (RBAC). Configure it with a **read-only** role for exploration.
Often-sufficient alternative: let Claude use the Snowflake CLI (`snow sql -q ...`) with a restricted role and an `ask` rule in the permissions.

### Cautionary messages

- An MCP server **acts with your rights**: use a test database, a read-only role, never production credentials.
- MCP tool responses enter the context: limit queries that return thousands of rows (Claude Code warns above 10,000 tokens of MCP output).
- Only install servers from known sources (official vendor, Anthropic directory, internal review).

Participants who want to try it: option D of Exercise 3.4 (the expected matrix is in the sheet's solution).

---

## 3:00 — 6.3 Skills, hooks and automation (40 min)

### Skills demo (5 min)

Open [`.claude/skills/dbt-model/SKILL.md`](../.claude/skills/dbt-model/SKILL.md). Points to show:
- the `description` (it is what triggers automatic loading);
- `$ARGUMENTS`, `allowed-tools` (tools pre-approved while the skill runs);
- [`sql-review`](../.claude/skills/sql-review/SKILL.md): `disable-model-invocation: true` (only via `/sql-review`) and the injection of a `` !`git diff ...` `` command executed before Claude reads the skill;
- [`data-quality-audit`](../.claude/skills/data-quality-audit/SKILL.md): `context: fork` + `agent: Explore` → runs in a read-only subagent, only the report comes back.

The same anatomy fits every stack: `/model-card` for a model (Exercise 3.4 A), an `/api-endpoint` skill that always adds a `TestClient` test. Run `/data-quality-audit data/raw/orders.csv` and compare with the "Business pitfalls" of the `CLAUDE.md` written in half-day 1.

### Hooks demo (5 min)

Open [`.claude/settings.json`](../.claude/settings.json) and the scripts in [`.claude/hooks/`](../.claude/hooks):

| Hook | Event | Effect |
| --- | --- | --- |
| `protect-files.sh` | `PreToolUse` on `Edit|Write` | Blocks any write to `.env`, `data/raw/`, `.git/`, `profiles.yml` |
| `block-destructive-sql.sh` | `PreToolUse` on `Bash` | Blocks `rm -rf`, `DROP/TRUNCATE TABLE`, `DELETE` without `WHERE`, dbt on `prod` |
| `format-python.sh` | `PostToolUse` on `Edit|Write` | `ruff format` + `ruff check --fix`; sends remaining errors back to Claude |

How it works: the hook receives a JSON description of the action on standard input; **exit code 2 = action blocked**, and the error message is sent back to Claude, which adapts.
Demo: "drop the raw.orders table in DuckDB" → blocked; Claude explains the block. `/hooks` lists the active hooks.

The hooks guard all three parts: the warehouse read by the API, the dashboard and the model cannot be dropped, and `api.py` or `churn_model.py` are formatted like the pipeline.

Key message: **a hook is a guarantee, an instruction in `CLAUDE.md` is a request**.

### Automating recurring tasks (5 min)

Non-interactive mode, for scripts, CI or a scheduled task:

```bash
claude -p "run /data-quality-audit data/raw/orders.csv and write the report to reports/quality.md" \
  --permission-mode dontAsk \
  --allowedTools "Read" "Edit(./reports/**)" "Bash(python *)" \
  --output-format json > run.json
```

`dontAsk` + a tool allowlist = nothing else can run. One use case per part (slide "Automate recurring tasks"):

| Part | Use case |
| --- | --- |
| Pipeline | daily data-quality report (above) |
| API | nightly smoke test: start `uvicorn`, `curl` `/health`, `/kpis`, `/customers`, flag personal data or a revenue gap (Exercise 3.4 C) |
| Churn | weekly report: rescore, compare the AUC with the recency baseline, list the top at-risk customers without emails |
| Common | automatic PR review (HD4), CI failure triage |

### Exercise 3.4 (25 min) · common

Each participant picks one, ideally in the part they work on day to day. Every option has a ready, explained answer in the sheet.

| Option | Topic | What | Expected result |
| --- | --- | --- | --- |
| A | data science | `/model-card <file>` skill (read-only) | on `legacy_churn.py`: label leakage (lines 28, 31), random split without seed (line 40), cancelled and 2031 orders, no baseline: not ready |
| B | generic | `Stop` hook running `pytest -q`, failures sent back (exit 2) | handles `stop_hook_active`, one retry and no infinite loop |
| C | backend | `scripts/api_smoke.sh`: `uvicorn` + `claude -p`, `curl` as the only command | shipped API: 4 FAIL (revenue +26%, injection, email of C00918, O000012); after 3.1 + 3.2: all PASS |
| D | data engineering | dbt MCP server, matrix "model → tests → untested columns" | same matrix as reading the YAML: MCP pays off on large projects |

Trainer notes: for B, check that they handle `stop_hook_active`, or Claude can loop forever on red tests. For C, ask why `pytest` + `TestClient` (Exercise 3.2) stays the CI gate: deterministic and free; `claude -p` adds a readable explanation of failures.

---

## 3:40 — Quiz and wrap-up (20 min)

**Quiz (6 min)**: the 8 questions in [questionnaire/quizzes.xlsx](../questionnaire/quizzes.xlsx) (one sheet per half-day), answered individually. Then give the answers ([solutions/quiz-answers.xlsx](../solutions/quiz-answers.xlsx)) and use the most-missed question to open the wrap-up.

1. Test first, business edge cases, review the diff: the same loop found the pipeline bugs, the API injection and the churn leakage.
2. Code is tested on every change (pipeline, API, dashboard), data on every load, a model on a later date against a baseline.
3. CLAUDE.md = request; hook/permission = guarantee; skill = procedure; MCP = connection; subagent = separate context.

**For HD4**: everyone pushes their fixes branch to the session repository (without merging). It holds the pipeline and dbt fixes (3.1), the API fix and its tests (3.2) and the churn model (3.3).
