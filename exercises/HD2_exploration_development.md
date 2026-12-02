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

## Exercise 2.3 — Optimise the legacy report (35 min)

[`src/retail_pipeline/legacy_report.py`](../src/retail_pipeline/legacy_report.py) computes monthly revenue by category. It takes about 90 seconds.

Goal: a new module `src/retail_pipeline/monthly_report.py`, under one second, **strictly identical result**.

Required method (give it to Claude):
1. run the old report **only once** and save its output as the reference (`tests/fixtures/monthly_report_reference.csv`);
2. diagnose the causes of slowness;
3. rewrite (vectorised pandas or DuckDB), with typing and docstrings;
4. write a test that compares the new output with the reference;
5. measure the gain.

Underlying question: does the old report make a questionable business choice on orders that appear several times? Should it be reproduced or fixed? Who decides?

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
