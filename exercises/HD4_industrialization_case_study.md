# HD4 — Industrialize and deliver

---

## Exercise 4.1 — From branch to reviewed PR (20 min)

Starting from your Half-day 3 fixes branch:

1. Check that each fix is in a separate commit, in the `type(scope): message` format (if not: have Claude reorganize the history, **on your branch only**).
2. "Use the data-reviewer subagent to review my changes." Address the blocking remarks.
3. Also run `/security-review`: what does it check?
4. Have Claude draft the PR description (context, cause, fix, quantified impact, tests, use of Claude Code), then **proofread and correct it yourself**.
5. Create the PR with `gh pr create`. Wait for CI. If Claude's automatic review comments, reply to it with `@claude` in the PR.

---

## Exercise 4.2 — End-to-end case study (95 min, pairs)

> RetailCo's sales leadership wants to identify, every month, **customers at risk of churning** in order to trigger a retention campaign.
> A customer is "at risk" if they have placed no order for more than **90 days** (**60 days** for VIPs), while having placed
> **at least 2 orders** in the preceding 12 months.
> Deliverables: a dbt table the BI team can use, and — depending on your track — a CRM export, a churn model or a dashboard page, **with no personal data in clear text**.

Pairs keep the track they picked in Exercise 2.3 (a pair can mix tracks: one builds the dbt table, the other milestone 4). Every track builds the same dbt table: the business rule lives in the warehouse.

### Milestones

| # | Milestone | Deliverable | ✔ |
| --- | --- | --- | --- |
| 1 | **Scoping** (10 min) — ask your questions to the business (the trainer) | `docs/cas_pratique.md`: assumptions, definitions, reference date, grain | |
| 2 | **Exploration and plan** (15 min) — Plan Mode | Plan validated by the trainer: models reused, files created, tests | |
| 3 | **dbt model** (25 min) | `marts/mart_customers_at_risk.sql` + YAML (grain, tests); `dbt build` green | |
| 4 | **Your track** (20 min) — see below | Code + tests; no name or email in clear text | |
| 5 | **Delivery** (15 min) | Branch, `data-reviewer` review, PR described, CI green | |
| 6 | **Review** (5 min) | `/usage` readout; one line added to `CLAUDE.md` or a skill proposed | |

(`cas_pratique` in the file name means "case study"; the name is kept as-is in the sample project.)

### Milestone 4 by track

**A. Data engineering — daily CRM export.** `src/retail_pipeline/export_at_risk.py` + pytest tests: only at-risk customers, a pseudonymized customer key (SHA-256 of the normalized email) instead of the email, a CSV in `exports/`.

**B. Data science — does a model beat the rule?** The 90-day rule is a guess. Extend your Half-day 2 dataset into `src/retail_pipeline/churn_model.py`:

```text
Train a scikit-learn Pipeline (StandardScaler + LogisticRegression) on the churn dataset
at as_of 2025-12-01 and evaluate it on the dataset at as_of 2026-03-01 (time-based
validation, never a random split). Report the test AUC of the model and of the
recency-only baseline. Then refit on the latest date whose 90-day outcome is known
(2026-05-26) and score the customers active at 2026-08-24. Write exports/churn_scores.csv
with customer_id and churn_score only. Keep the Half-day 3 leakage test green.
```

Expected: model AUC about **0.72** against **0.65** for recency alone; churn rate in the test set about 34%. Then compare: how many of the mart's at-risk customers are in your top 500 scores?

**C. Front-end app — a retention page.** Add a "Customers at risk" section to your Half-day 2 dashboard, reading `marts.mart_customers_at_risk`: number of at-risk customers by segment, the 12-month revenue at stake, and the list sorted by revenue. Show `customer_id`, never the email or the name. If the mart does not exist yet, the page must say so instead of crashing. Test both cases with `AppTest`.

Expected at `as_of_date = 2026-09-01`: **525** at-risk customers (199 VIP, 152 B2B, 174 B2C).

### Requirements

- The result must be **reproducible**: same input, same reference date → same output.
- Cancelled orders and future dates must not skew the calculation.
- No name or email in clear text in the export, the scores or the app; no customer data displayed in full in the conversation.
- Tests: at minimum `unique`/`not_null` on the key, a test of the business rule, and tests for your milestone 4 (pytest, or `AppTest` for the app).

### Presentation (5 min per pair)

Your initial plan, what Claude did well, what you had to correct, the session cost, what you would change in the project's `CLAUDE.md` or skills.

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
