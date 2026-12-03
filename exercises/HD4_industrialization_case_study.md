# HD4 — Industrialize and deliver

Each exercise ends with a solution: try first, then open it.

---

## Exercise 4.1 — From branch to reviewed PR (20 min) · common

Starting from your Half-day 3 branch (bug fixes, dashboard tests, churn model):

1. Check that each fix is in a separate commit, in the `type(scope): message` format. If not, ask Claude to reorganise the history, **on your branch only**.
2. Ask: `use the data-reviewer subagent to review my changes`. Address the blocking remarks.
3. Run `/security-review`. What does it check?
4. Ask Claude to draft the PR description (context, cause, fix, quantified impact, tests, use of Claude Code), then **proofread and correct it yourself**.
5. Create the PR: `gh pr create`, or push the branch and open the PR on GitHub. Wait for CI. If Claude's automatic review comments, reply with `@claude` in the PR.

<details>
<summary><b>Solution — explained</b></summary>

**1. Commits.** A good history after half-day 3 looks like:

```text
fix(transform): parse French amounts with a thousands separator
fix(transform): keep the latest version of each order
fix(transform): convert to EUR by multiplying by the FX rate
fix(fct_orders): aggregate payments per order before the join
test(app): AppTest tests for the sales dashboard
feat(churn): train and evaluate the churn model over time
```

One intent per commit: the reviewer can read, and revert, each fix on its own. Prompt if needed: `reorganise the commits of this branch since main into one commit per fix, in the type(scope): message format; do not touch main`.

**2. `data-reviewer`.** It runs in its own context, without your conversation: it judges the diff alone. Typical blocking remarks: a fix without a regression test; `fillna(0)` on `paid_amount` hiding orders with no payment; a test that reads the real warehouse instead of a fixture.

**3. `/security-review`** looks at the pending changes for security issues: secrets in the code, injection (here: SQL built with f-strings), personal data exposed, unsafe file access. In this project the f-string SQL only receives dates and fixed FX rates, never user text, so it is acceptable; say why in the PR.

**4. PR description.** A good one, proofread:

```markdown
## Context
Management control reported revenue above accounting, missing B2B amounts and a low return rate.
## Causes and fixes
- French amounts with a thousands separator became NULL (366 orders, ≈ €572k).
- The oldest version of each order was kept (1,000 orders with a stale status).
- FX conversion divided instead of multiplying (4,058 orders).
- fct_orders joined payments without aggregating: 2,796 duplicate rows (≈ €901k).
## Tests
One failing-first regression test per bug; pytest and dbt build green.
## Use of Claude Code
Investigation and fixes with Claude Code; each test seen failing; reviewed by the data-reviewer subagent and by me.
```

What to correct in Claude's draft: figures it did not measure, a vague "improved performance", and anything it claims to have tested without proof.

**5. CI** (`.github/workflows/ci.yml`) runs ruff, pytest, data generation and `dbt build`. It must be green before merging. The Claude review is a second opinion; **the human approval is what signs off**.

</details>

---

## Exercise 4.2 — End-to-end case study (95 min, pairs) · all three topics

> RetailCo's sales leadership wants to identify, every month, **customers at risk of churning** in order to trigger a retention campaign.
> A customer is "at risk" if they have placed no order for more than **90 days** (**60 days** for VIPs), while having placed
> **at least 2 orders** in the preceding 12 months.
> Deliverables: a **dbt table** the BI team can use (data engineering), a **churn model** that checks whether the 90-day rule is the right one (data science), and a **retention page** in the sales dashboard (front-end). **No personal data in clear text** anywhere.

Every pair does all the milestones.

| # | Milestone | Topic | Deliverable | ✔ |
| --- | --- | --- | --- | --- |
| 1 | **Scoping** (10 min) — ask your questions to the business (the trainer) | common | `docs/cas_pratique.md`: assumptions, definitions, reference date, grain | |
| 2 | **Plan** (5 min) — Plan Mode | common | Plan validated by the trainer: models reused, files created, tests | |
| 3 | **dbt table** (20 min) | data engineering | `marts/mart_customers_at_risk.sql` + YAML (grain, tests); `dbt build` green | |
| 4 | **Model vs rule** (20 min) | data science | churn scores for today's active customers; how many at-risk customers the model also ranks high | |
| 5 | **Retention page** (20 min) | front-end | "Customers at risk" section in `app/dashboard.py` + `AppTest` tests | |
| 6 | **Delivery** (10 min) | common | Branch, `data-reviewer` review, PR described, CI green | |
| 7 | **Review** (5 min) | common | `/usage` readout; one line added to `CLAUDE.md` or a skill proposed | |

(`cas_pratique` in the file name means "case study"; the name is kept as-is in the sample project.)

Ready-made prompts for milestones 3 to 5 (after your plan is validated):

```text
M3: Create dbt_project/models/marts/mart_customers_at_risk.sql: one row per customer (all
customers), as of var('as_of_date', '2026-09-01'), counting only non-cancelled orders up to
as_of_date (fct_orders is fixed since half-day 3). Columns: customer_id, email, segment, days_since_last_order, orders_last_12m,
revenue_last_12m, inactivity_threshold_days (60 for VIP, else 90), is_at_risk. Add the YAML
(grain, unique + not_null on customer_id) and a singular test of the business rule.
Run dbt build --select +mart_customers_at_risk until green.
```

```text
M4: In src/retail_pipeline/churn_model.py add a main(): train at 2025-12-01, print the test
metrics at 2026-03-01, then refit on 2026-05-26 (the latest date whose 90-day outcome is
known) and score the customers active at 2026-08-24. Write exports/churn_scores.csv with
customer_id and churn_score only. Then tell me how many of the mart's at-risk customers are
in the dataset at 2026-08-24, and how many of those are in the top 500 scores.
```

```text
M5: In app/dashboard.py, add a "Customers at risk" section reading
marts.mart_customers_at_risk: number of at-risk customers, their 12-month revenue at stake,
a bar chart by segment, and the list sorted by revenue with customer_id, segment,
days_since_last_order and revenue_last_12m only (never email or name). If the table does not
exist, show a short message instead of crashing. Add AppTest tests for both cases.
```

### Requirements

- The result must be **reproducible**: same input, same reference date → same output (no `current_date` in the dbt model).
- Cancelled orders and future dates must not skew the calculation.
- No name or email in clear text in the scores file or on screen; no customer data displayed in full in the conversation.
- Tests: `unique`/`not_null` on the key and a test of the business rule (dbt), the leakage test still green (model), `AppTest` tests (page).

### Presentation (5 min per pair)

Your initial plan, what Claude did well, what you had to correct, the session cost, what you would change in the project's `CLAUDE.md` or skills.

<details>
<summary><b>Solution — explained</b></summary>

**1. Scoping — the business answers** (the trainer gives them only if asked; asking is the skill):
- reference date: a parameter `as_of_date`, default **2026-09-01** (the data stops at the end of August 2026);
- orders counted: statuses `delivered`, `shipped`, `returned` (not `cancelled`); future dates ignored;
- "preceding 12 months" = the 365 days before `as_of_date`;
- grain: one row per customer, **all** customers, with a boolean `is_at_risk`.

**2. Plan.** A plan the trainer accepts names the grain, reuses existing models (`fct_orders`, fixed in half-day 3, and `stg_customers`), lists the files, and lists the tests **before** any code.

**3. dbt table** — full file: `solutions/dbt_project/models/marts/mart_customers_at_risk.sql`. The logic: filter the orders (statuses `delivered`, `shipped`, `returned`, and order date on or before `as_of_date`), aggregate per customer (last order date, orders and revenue in the 365 days), join all customers, then:

```sql
case when c.segment = 'VIP' then 60 else 90 end as inactivity_threshold_days
...
coalesce(days_since_last_order > inactivity_threshold_days and orders_last_12m >= 2, false) as is_at_risk
```

The `coalesce(..., false)` matters: a customer with no order at all has a NULL `days_since_last_order`, and must be `false`, not NULL.

The singular test returns the rows that break the rule (`solutions/dbt_project/tests/assert_at_risk_rule.sql`). Expected: **525 at-risk customers** out of 2,000 (**199 VIP, 152 B2B, 174 B2C**). A gap of a few dozen usually comes from another assumption (statuses, the 365-day boundary). Pitfalls: forgetting the VIP threshold, counting cancelled orders, `current_date` (not reproducible), building on `fct_orders` before the half-day 3 fix (fan-out), future dates giving a negative `days_since_last_order`.

**4. Model vs rule** — `main()` in `solutions/src/retail_pipeline/churn_model.py`; run `python -m retail_pipeline.churn_model`:

```text
Test at 2026-03-01: auc_model 0.718, auc_recency_baseline 0.645, churn_rate 0.338, customers 1504
1347 active customers scored -> exports/churn_scores.csv
```

Why refit at 2026-05-26: it is the last date whose 90-day outcome is known (2026-08-24 minus 90 days). Comparison with the rule: of the 525 at-risk customers, **356** are still active at 2026-08-24, and **243** of those are in the model's top 500. The other 169 have not ordered for over 180 days: they have most likely already left, which the rule still counts as "at risk". The debate for the presentation: the rule is simple to explain, the model ranks better; the business decides, possibly using both.

**5. Retention page** — the "Customers at risk" section of `solutions/app/dashboard.py`:

```python
at_risk = con.sql("""select customer_id, segment, days_since_last_order, revenue_last_12m
                     from marts.mart_customers_at_risk where is_at_risk
                     order by revenue_last_12m desc""").df()
r1.metric("Customers at risk", f"{len(at_risk):,}")
r2.metric("12-month revenue at stake (EUR)", f"{at_risk['revenue_last_12m'].sum():,.0f}")
st.bar_chart(at_risk["segment"].value_counts())
st.dataframe(at_risk, hide_index=True)
```

Expected: **525** customers at risk, **763,798 EUR** at stake. The columns are listed explicitly: a `select *` would put the email on screen. The page checks `information_schema.tables` first and shows a message if the table does not exist; the tests in `solutions/tests/test_dashboard.py` cover both cases.

**6–7. Delivery and review**: as in 4.1. A good `CLAUDE.md` line to add: "Churn: features strictly before `as_of`; validate over time, never a random split".

</details>

---

## 🚀 Bonus — The CRM export · data engineering

For pairs that finish early: a daily CSV for the CRM tool with the at-risk customers only, and **no clear-text email**: `src/retail_pipeline/export_at_risk.py` + pytest tests. Columns: `customer_key` (SHA-256 of the normalised email), `segment`, `days_since_last_order`, `orders_last_12m`, `revenue_last_12m`.

<details>
<summary><b>Solution — explained</b></summary>

Full files: `solutions/src/retail_pipeline/export_at_risk.py` and `solutions/tests/test_export_at_risk.py`. The key function:

```python
def pseudonymize_email(email: str | None) -> str | None:
    if email is None or pd.isna(email):
        return None
    normalized = str(email).strip().lower()
    if not normalized:
        return None
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()
```

Normalise **before** hashing (trim, lowercase): `Camille.Martin1@EXAMPLE.com` and `camille.martin1@example.com` are the same person and must give the same key, or the CRM sees two customers. Customers with no email cannot be matched in the CRM, so they are left out: **499 exported** of the 525, 26 without an email. The test checks that the output has no `@` and no `customer_id` in clear.

</details>

---

## Quiz — Half-day 4 (8 questions, 6 min)

One answer per question. The trainer gives the answers at the end.

1. A CI job runs `claude "review this diff"` and hangs until it times out. What is the fix?
   A) Raise the CI timeout to two hours.
   B) Run it with `-p`, so it runs non-interactively and exits after answering.
   C) Pipe `yes` into the command.
   D) Run it in a Docker container.

2. A CI pipeline needs Claude's review results as machine-readable data for a dashboard, and separately asks Claude to generate tests. How should you call Claude Code?
   A) The review with `claude -p --output-format json`; the tests in a separate `claude -p` call.
   B) Both tasks with `--output-format json` in one call.
   C) Plain `claude -p` for both, and parse the text with regular expressions.
   D) Both tasks in one `claude -p` call, to make a single request.

3. A scheduled GitHub Actions workflow (`claude-code-action`) uses a plain-text prompt asking Claude to label stale issues. The run finishes, but nothing is labelled. What is the most likely cause?
   A) The model is too small to label issues.
   B) Scheduled workflows have no access to the repository.
   C) A plain-text prompt gives Claude no tools until you allow them with `--allowedTools` in `claude_args`.
   D) The prompt must start with `@claude`.

4. A pipeline has Claude generate a dbt model and then, in the same session, review it before the PR. The reviews almost never find issues, but humans do. What should you change?
   A) Ask the same session to be more critical and list at least five issues.
   B) Run the review in a separate session that sees the code but not the reasoning that produced it.
   C) Give the same session a longer review checklist.
   D) Run the review twice in the same session.

5. You want three Claude Code sessions to work on three independent features of the same repository at the same time. What setup do you use?
   A) One Git worktree per feature branch, with one Claude session in each.
   B) Clone the repository three times into the same folder.
   C) Three sessions in the same folder, each on a different branch.
   D) One session that switches branches between tasks.

6. Two Claude sessions work in parallel worktrees on two features, and both must change `dbt_project/models/marts/_marts.yml`. What is the best plan?
   A) Let both edit the file freely and resolve the conflicts at merge time.
   B) Copy the file into each branch under a new name.
   C) Sequence it: merge one branch first, then rebase the other before it edits the file.
   D) Have both sessions work in the same worktree.

7. After an hour of investigation, Claude understands why the legacy report is slow. You want to try two competing fixes (vectorised pandas vs. DuckDB) without one polluting the other. What do you do?
   A) Try both, one after the other, in the same session, reverting in between.
   B) Start two fresh sessions and redo the investigation in each.
   C) Fork the session, so both attempts start from the same investigated state and evolve separately.
   D) Ask Claude to describe both fixes in one answer and pick one.

8. After a long session, Claude keeps referring to file contents that teammates have since changed. What is the best way to continue?
   A) Start a fresh session with a summary of the findings, and re-read the files that changed.
   B) Start from scratch with no summary, to avoid any bias.
   C) Run `/compact` and carry on.
   D) Stay in the same session and tell Claude which files changed.
