# HD4 — Industrialize and deliver

Today: deliver the churn model as a reviewed PR (data science), then build the case study end to end: a dbt table (data engineering), a model compared with the business rule (data science), an API endpoint and a retention page (backend + front-end). Each exercise ends with a solution: try first, then open it.

---

## Exercise 4.1 — From branch to reviewed PR (20 min) · data science

Your half-day 3 branch `fix/<your-name>` mixes three intents: pipeline fixes, API fixes and tests, and the churn model. **One PR = one intent**: today you deliver **the churn model of Exercise 3.3** on its own branch, as a PR a reviewer can read in 10 minutes. (The trainer showed the same flow on the API SQL-injection fix in the demo.)

1. Build the branch. Prompt:

   ```text
   Create the branch feat/churn-model from main. Bring over from fix/<your-name> only the
   churn work: src/retail_pipeline/churn_model.py and tests/test_churn_model.py. Make one
   commit per intent in the type(scope): message format, with one line of why. Do not touch
   main or fix/<your-name>. Then run pytest -q and show me git log --oneline main..HEAD.
   ```

2. Independent review: `use the data-reviewer subagent to review my changes`. Address the blocking remarks.
3. Run `/security-review`. What does it check, and what does it say about `QUERY.format(as_of=...)` in `churn_model.py`?
4. Ask Claude to draft the PR description:

   ```text
   Draft the PR description in English: context (why legacy_churn.py's "AUC 1.0" cannot be
   trusted), what the change does, results measured on a later date than training, tests,
   use of Claude Code. Only figures you have measured in this session; say which command
   produced each one.
   ```

   Then **proofread and correct it yourself**.
5. Create the PR: `gh pr create`, or push the branch and open the PR on GitHub. Wait for CI. If Claude's automatic review comments, reply with `@claude` in the PR, for example: `@claude why is the recency baseline scored on recency_days directly and not on its inverse?`

<details>
<summary><b>Solution — explained</b></summary>

**1. Branch.** `git log --oneline main..HEAD` should show something like:

```text
feat(churn): build_dataset with features strictly before as_of and a 90-day label
test(churn): fixture tests for the active population, the label and leakage
feat(churn): train and evaluate the model over time against a recency baseline
```

Claude typically uses `git checkout fix/<your-name> -- <files>` or `git cherry-pick`, then commits. Check that **no pipeline or API file** came along (`git diff --stat main..HEAD` lists only the two churn files): a PR that mixes intents cannot be reverted cleanly. `pytest -q` → the shipped tests plus `test_churn_model.py` pass.

**2. `data-reviewer`.** It runs in its own context, without your conversation: it judges the diff alone. Typical blocking remarks on a model PR:
- a feature computed with `<=` instead of `<` on `as_of` (leakage: the `test_no_leakage_from_orders_after_as_of` test is the proof that it is not the case);
- a random `train_test_split` anywhere (the model must be tested at a later date: trained at 2025-12-01, tested at 2026-03-01);
- a test that reads `data/retail.duckdb` instead of the in-memory fixture;
- no baseline: an AUC alone says nothing, it must beat recency alone.

**3. `/security-review`** looks at the pending changes for security issues: secrets in the code, injection, personal data exposed, unsafe file access. Here `QUERY.format(as_of=...)` builds SQL with string formatting, but the value is a `datetime.date` turned into ISO text by the code, never user input: acceptable, say why in the PR. Compare with `/kpis` in the demo, where the string came straight from the URL: that one was injectable. If the PR also writes `exports/churn_scores.csv`, check it holds `customer_id` and `churn_score` only, no email.

**4. PR description.** A good one, proofread:

```markdown
## Context
legacy_churn.py announces "AUC 1.0, ready for production". Its label (no order in the last
90 days before 2026-09-01) is computed from its own feature days_since_last: the model reads
the answer. It also uses a random split and counts cancelled and future-dated orders.
## Change
- build_dataset(con, as_of): customers active at as_of (an order in the previous 180 days),
  features from orders strictly before as_of, label = no non-cancelled order in the next 90 days.
- train / evaluate: StandardScaler + LogisticRegression, trained at 2025-12-01, tested at
  2026-03-01, compared with a recency-only baseline.
## Results (test at 2026-03-01: 1,504 customers, 33.8% churn)
AUC 0.72 for the model vs 0.65 for recency alone. Not comparable with the legacy 1.0,
which measured the label against itself. legacy_churn.py stays in place: removing it is a separate PR.
## Tests
tests/test_churn_model.py on an in-memory fixture: active population, label, exact recency,
no leakage (an order after as_of changes the label only, never a feature).
## Use of Claude Code
Branch, commits and draft written with Claude Code; metrics re-run by me; reviewed by the
data-reviewer subagent and by me.
```

What to correct in Claude's draft: "AUC dropped from 1.0 to 0.72" (it did not drop, the 1.0 was never real), "production-ready", figures it did not measure, and anything it claims to have tested without proof.

**5. CI** (`.github/workflows/ci.yml`) runs ruff, pytest (including your churn tests), data generation and `dbt build`. It must be green before merging. To the `@claude` question, the expected answer: a higher `recency_days` means a higher churn risk, so the raw value is already a score in the right direction for the AUC. The Claude review is a second opinion; **the human approval is what signs off**.

</details>

---

## Exercise 4.2 — End-to-end case study (95 min, pairs) · all three topics

> RetailCo's sales leadership wants to identify, every month, **customers at risk of churning** in order to trigger a retention campaign.
> A customer is "at risk" if they have placed no order for more than **90 days** (**60 days** for VIPs), while having placed
> **at least 2 orders** in the preceding 12 months.
> Deliverables: a **dbt table** the BI team can use (data engineering), a **churn model** that checks whether the 90-day rule is the right one (data science), an **API endpoint** the CRM campaign tool calls, and a **retention page** in the sales dashboard (backend + front-end). **No personal data in clear text** anywhere.

Every pair does all the milestones. Work on a new branch `feat/customers-at-risk` created from your half-day 3 branch (`fct_orders` and the API are fixed there; a pair that skipped those starts from the solutions of the half-day 3 sheet).

| # | Milestone | Topic | Deliverable | ✔ |
| --- | --- | --- | --- | --- |
| 1 | **Scoping** (10 min) — ask your questions to the business (the trainer) | common | `docs/case_study.md`: assumptions, definitions, reference date, grain | |
| 2 | **Plan** (5 min) — Plan Mode | common | Plan validated by the trainer: models reused, files created, tests | |
| 3 | **dbt table** (25 min) | data engineering | `marts/mart_customers_at_risk.sql` + YAML (grain, tests) + business-rule test; `dbt build` green | |
| 4 | **Model vs rule** (15 min) | data science | churn scores for today's active customers; how many at-risk customers the model also ranks high | |
| 5 | **API + retention page** (20 min) | backend + front-end | `GET /customers/at-risk` in `api.py` + `TestClient` tests; "Customers at risk" section in `app/dashboard.py` + `AppTest` tests | |
| 6 | **Delivery** (10 min) | common | Branch, `data-reviewer` review, PR described, CI green | |
| 7 | **Review** (5 min) | common | `/usage` readout; one line added to `CLAUDE.md` or a skill proposed | |

The milestones add up to 90 minutes: 5 minutes of slack for the pair that gets stuck.

Ready-made prompts for milestones 3 to 5 (after your plan is validated):

```text
M3: Create dbt_project/models/marts/mart_customers_at_risk.sql: one row per customer (all
customers), as of var('as_of_date', '2026-09-01'), counting only non-cancelled orders up to
as_of_date (fct_orders is fixed since half-day 3). Columns: customer_id, email, segment,
days_since_last_order, orders_last_12m, revenue_last_12m, inactivity_threshold_days (60 for
VIP, else 90), is_at_risk. Add the YAML (grain, unique + not_null on customer_id) and a
singular test of the business rule. Run dbt build --select +mart_customers_at_risk until green.
```

```text
M4: In src/retail_pipeline/churn_model.py add a main(): train at 2025-12-01, print the test
metrics at 2026-03-01, then refit on 2026-05-26 (the latest date whose 90-day outcome is
known) and score the customers active at 2026-08-24. Write exports/churn_scores.csv with
customer_id and churn_score only. Then tell me how many of the mart's at-risk customers are
in the dataset at 2026-08-24, and how many of those are in the top 500 scores.
```

```text
M5a (backend): In src/retail_pipeline/api.py add GET /customers/at-risk, declared BEFORE
GET /customers/{customer_id}. It reads marts.mart_customers_at_risk where is_at_risk, takes an
optional segment filter passed as a bound parameter (never an f-string), and returns a list
sorted by revenue_last_12m desc with customer_id, segment, days_since_last_order,
orders_last_12m and revenue_last_12m only (never email or name). In tests/test_api.py, with a
fixture DuckDB that contains the mart (including an email column), test: only at-risk rows,
sorted, no email key; the segment filter; an injection attempt in segment returns [];
/customers/at-risk is not answered by /customers/{customer_id}. Show each test failing first.
```

```text
M5b (front-end): In app/dashboard.py, add a "Customers at risk" section reading
marts.mart_customers_at_risk: number of at-risk customers, their 12-month revenue at stake,
a bar chart by segment, and the list sorted by revenue with customer_id, segment,
days_since_last_order and revenue_last_12m only (never email or name). If the table does not
exist, show a short message instead of crashing. Add AppTest tests for both cases.
```

### Requirements

- The result must be **reproducible**: same input, same reference date → same output (no `current_date` in the dbt model).
- Cancelled orders and future dates must not skew the calculation.
- No name or email in clear text in the scores file, in the API response or on screen; no customer data displayed in full in the conversation.
- Tests: `unique`/`not_null` on the key and a test of the business rule (dbt), the leakage test still green (model), `TestClient` tests (endpoint), `AppTest` tests (page).

### Presentation (5 min per pair)

Your initial plan, what Claude did well, what you had to correct, the session cost, what you would change in the project's `CLAUDE.md` or skills.

<details>
<summary><b>Solution — explained</b></summary>

**1. Scoping — the business answers** (the trainer gives them only if asked; asking is the skill):
- reference date: a parameter `as_of_date`, default **2026-09-01** (the data stops at the end of August 2026);
- orders counted: statuses `delivered`, `shipped`, `returned` (not `cancelled`); future dates ignored;
- "preceding 12 months" = the 365 days before `as_of_date`;
- grain: one row per customer, **all** customers, with a boolean `is_at_risk`;
- the CRM campaign tool needs: at-risk customers only, `customer_id`, segment and the three metrics, highest revenue first; it never needs the email (the CRM already has it, keyed by `customer_id`).

**2. Plan.** A plan the trainer accepts names the grain, reuses existing models (`fct_orders`, fixed in half-day 3, and `stg_customers`), lists the files (mart + YAML + test, `churn_model.py`, `api.py` + `tests/test_api.py`, `app/dashboard.py` + `tests/test_dashboard.py`), and lists the tests **before** any code.

**3. dbt table (data engineering)** — full file: `solutions/dbt_project/models/marts/mart_customers_at_risk.sql`. The logic: filter the orders (statuses `delivered`, `shipped`, `returned`, and order date on or before `as_of_date`), aggregate per customer (last order date, orders and revenue in the 365 days), join all customers, then:

```sql
case when c.segment = 'VIP' then 60 else 90 end as inactivity_threshold_days
...
coalesce(days_since_last_order > inactivity_threshold_days and orders_last_12m >= 2, false) as is_at_risk
```

The `coalesce(..., false)` matters: a customer with no order at all has a NULL `days_since_last_order`, and must be `false`, not NULL.

The singular test returns the rows that break the rule (`solutions/dbt_project/tests/assert_at_risk_rule.sql`). Expected: **525 at-risk customers** out of 2,000 (**199 VIP, 152 B2B, 174 B2C**). A gap of a few dozen usually comes from another assumption (statuses, the 365-day boundary). Pitfalls: forgetting the VIP threshold, counting cancelled orders, `current_date` (not reproducible), building on `fct_orders` before the half-day 3 fix (fan-out), future dates giving a negative `days_since_last_order`.

The mart keeps `email` for the BI team, inside the warehouse. That is precisely why the endpoint and the page must list their columns: the table has the email, what leaves it must not.

**4. Model vs rule (data science)** — `main()` in `solutions/src/retail_pipeline/churn_model.py`; run `python -m retail_pipeline.churn_model`:

```text
Test at 2026-03-01: auc_model 0.718, auc_recency_baseline 0.645, churn_rate 0.338, customers 1504
1347 active customers scored -> exports/churn_scores.csv
```

Why refit at 2026-05-26: it is the last date whose 90-day outcome is known (2026-08-24 minus 90 days). Comparison with the rule: of the 525 at-risk customers, **356** are still active at 2026-08-24, and **243** of those are in the model's top 500. The other 169 have not ordered for over 180 days: they have most likely already left, which the rule still counts as "at risk". The debate for the presentation: the rule is simple to explain, the model ranks better; the business decides, possibly using both.

**5a. API endpoint (backend).** The route, in `solutions/src/retail_pipeline/api.py`:

```python
@app.get("/customers/at-risk")          # must come BEFORE /customers/{customer_id}
def customers_at_risk(con: Con, segment: str | None = None) -> list[dict]:
    """At-risk customers for the CRM campaign, highest revenue first. No personal data."""
    cur = con.execute("""
        select customer_id, segment, days_since_last_order, orders_last_12m,
               round(revenue_last_12m, 2)::double as revenue_last_12m
        from marts.mart_customers_at_risk
        where is_at_risk and (? is null or segment = ?)
        order by revenue_last_12m desc, customer_id""", [segment, segment])
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row, strict=True)) for row in cur.fetchall()]
```

Three things to understand:
- **Route order.** FastAPI matches routes in the order they are declared. Declared after `/customers/{customer_id}`, the call `/customers/at-risk` is answered by `get_customer` with `customer_id = "at-risk"` → **404 "customer not found"** (try it on the shipped API: that is exactly what it returns today). The test `test_at_risk_route_is_not_shadowed` catches it.
- **Bound parameters** (`?`), as in the half-day 3 fix of `/kpis`: `segment=x' or '1'='1` returns `[]`, not every customer.
- **Explicit columns**: the mart has an `email` column; `select *` would send it to the CRM.

Expected on the real warehouse (`uvicorn retail_pipeline.api:app --reload`, then `/docs`): **525** customers; the first one is **C00635** (B2B, 142 days without an order, 6 orders, **7,284.10 EUR**); `?segment=VIP` → **199**; the revenue column adds up to **763,797.80 EUR**. The four tests in `solutions/tests/test_api.py` run on a fixture DuckDB with two or three rows in the mart, one of them not at risk and all with an email.

**5b. Retention page (front-end)** — the "Customers at risk" section of `solutions/app/dashboard.py`:

```python
at_risk = con.sql("""select customer_id, segment, days_since_last_order, revenue_last_12m
                     from marts.mart_customers_at_risk where is_at_risk
                     order by revenue_last_12m desc""").df()
r1.metric("Customers at risk", f"{len(at_risk):,}")
r2.metric("12-month revenue at stake (EUR)", f"{at_risk['revenue_last_12m'].sum():,.0f}")
st.bar_chart(at_risk["segment"].value_counts())
st.dataframe(at_risk, hide_index=True)
```

Expected: **525** customers at risk, **763,798 EUR** at stake: the same figures as the endpoint, because both read the same mart. The columns are listed explicitly: a `select *` would put the email on screen. The page checks `information_schema.tables` first and shows a message if the table does not exist; the tests in `solutions/tests/test_dashboard.py` cover both cases.

**6–7. Delivery and review**: as in 4.1. A good `CLAUDE.md` line to add: "API: list the columns of every response, bound parameters only, specific routes before `/{id}` routes" or "Churn: features strictly before `as_of`; validate over time, never a random split".

</details>

---

## 🚀 Bonus — The CRM export · data engineering

For pairs that finish early: a daily CSV for CRM tools that cannot call the API, with the at-risk customers only, and **no clear-text email**: `src/retail_pipeline/export_at_risk.py` + pytest tests. Columns: `customer_key` (SHA-256 of the normalised email), `segment`, `days_since_last_order`, `orders_last_12m`, `revenue_last_12m`.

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

[Quiz — Half-day 4 (Excel, sheet "Half-day 4")](../questionnaire/quizzes.xlsx)

[Answers, with explanations (Excel, sheet "Half-day 4")](../solutions/quiz-answers.xlsx)
