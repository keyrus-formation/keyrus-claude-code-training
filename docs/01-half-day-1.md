# Half-day 1 — Getting started with Claude Code

**Themes covered**: 1. Introduction and fundamentals · 2. Prompting & context engineering
**Participant exercises**: [`exercises/HD1_getting_started.md`](../exercises/HD1_getting_started.md)

The session start time is up to the organiser (e.g. 09:00 or 13:30); the plan below uses elapsed time from the start (4 hours in total).

| Elapsed | Duration | Sequence | Format |
| --- | --- | --- | --- |
| 0:00 | 15 min | Welcome, round table, expectations | Discussion |
| 0:15 | 35 min | 1.1 From chat assistant to agent | Talk + demo |
| 0:50 | 30 min | 1.2 Installation, configuration, permissions | Demo + practice |
| 1:20 | 30 min | **Exercise 1.1** — First contact with RetailCo | Individual practice |
| 1:50 | 15 min | Break | |
| 2:05 | 30 min | 2.1 Writing effective instructions | Talk + **Exercise 1.2** |
| 2:35 | 25 min | 2.2 Context: window, `CLAUDE.md`, memory | Talk + demo |
| 3:00 | 30 min | **Exercise 1.3** — Write the project's `CLAUDE.md` | Practice |
| 3:30 | 20 min | 2.3 Plan Mode and decomposition + **Exercise 1.4** | Demo + practice |
| 3:50 | 10 min | Quiz, wrap-up, preparing half-day 2 | Individual + discussion |

---

## 0:00 — Welcome (15 min)

Round table, one sentence each: role (data engineer, data scientist, developer, analyst, architect), usual stack (SQL/dbt/Spark, pandas/scikit-learn, Python APIs/front-end…), current AI usage (none / ChatGPT / Copilot / Cursor / Claude Code).
Note the "already users" profiles on the board: they will act as reference buddies.

**The opening demo (5 min): what you will build.** Slide "What you will build in four half-days", then the finished application, running:

```bash
streamlit run showcase/app.py      # needs pip install -e ".[app,ds,api]"
```

Launch it before the session: the first launch takes about 30 seconds (`showcase/build.py` loads the raw files into its own `showcase/.build/retailco.duckdb`, runs `dbt build` with the solution models and trains the solution churn model). It never touches `data/retail.duckdb` or the shipped code participants work on. What runs:

| Part | What you show | Where it comes from |
| --- | --- | --- |
| Front-end | **Sales dashboard** page: revenue €5.74M, orders, basket, monthly chart, segment and channel filters, the customers-at-risk section | `solutions/app/dashboard.py` |
| Backend | the RetailCo API served for real on http://127.0.0.1:8765: open `/docs` from the sidebar and try `GET /customers/at-risk` | `solutions/src/retail_pipeline/api.py` |
| Data engineering | the warehouse behind both: fixed `fct_orders`, `mart_customers_at_risk`, all dbt tests green | `dbt_project/` + `solutions/dbt_project/` |
| Data science + case study | **Retention campaign** page: 525 customers at risk (€764k at stake), fetched live from the API, each with the churn model's score; AUC 0.72 vs 0.65 for recency alone; switch the segment to show the API call change | `solutions/src/retail_pipeline/churn_model.py`, `showcase/retention.py` |

The story to tell: RetailCo's data flows through three layers, one per part of the training. **Data engineering** turns raw files into clean tables, **backend + front-end** serves them (an API for the CRM, a dashboard for sales), **data science** predicts who will leave. They feed each other: a bug in the tables becomes a wrong figure in the API and a wrong input for the model. Same lesson three times: something runs and looks right; their job is to build it with Claude Code and **prove every figure**. Every half-day gives each part about a third of the examples, demos and exercises.

Set the ground rules: 50% practice, one running project, we break things on purpose, and we never work on real client data during the training.

---

## 0:15 — 1.1 From chat assistant to agent (35 min)

### Key messages

**An LLM (Large Language Model) in chat mode** receives text and returns text. You are the one who copies the code, runs it, and pastes the error back.
**An agent** receives a goal, then **loops**: it gathers context, acts with tools, checks the result, and starts again until the goal is reached (or it needs you).

```
            ┌──────────────────────────────────────────┐
   goal  →  │ 1. Gather context (read, search)          │
            │ 2. Act (edit, run a command)              │ ← you can interrupt (Esc)
            │ 3. Verify (tests, output, errors)         │   and redirect at any time
            └──────────────┬───────────────────────────┘
                           └── loops until "done" or a question to the human
```

| | Chat assistant | Agent (Claude Code) |
| --- | --- | --- |
| Access to code | What you paste | The whole repository, on demand |
| Execution | None | Shell commands, tests, dbt, git |
| Verification | By you | By itself, if you give it the means |
| Unit of work | One answer | One task (dozens of actions) |
| Main risk | Wrong answer | Wrong **action** (overwritten file, dangerous command) |
| Your role | Question writer | **Project manager + reviewer** |

**Claude Code's tools** (show them in the demo, without going into detail): file reading, search (`Grep`, `Glob`), editing (`Edit`, `Write`), execution (`Bash`), web (`WebFetch`, `WebSearch`), delegation to subagents, and all extensions (MCP, skills) covered in half-day 3.

**Where Claude Code is used**: terminal (the core of the training), VS Code and JetBrains extensions, desktop app, web (claude.ai/code), Slack, GitHub Actions / GitLab CI. Same engine, same configuration files.

### Demo (15 min)

In the RetailCo repository, default mode, prompt projected on screen:

```text
what does this project do? describe its three parts (pipeline and dbt, API and dashboard, churn score) in 5 lines, and give the command to run each
```

Comment live: **Claude received nothing but the question**; it decides on its own to read the README and `pyproject.toml`, to list `src/`, and to open `api.py` and `legacy_churn.py`. Point out the tool calls displayed. Expected commands: `python -m retail_pipeline.pipeline` then `dbt build` (pipeline), `uvicorn retail_pipeline.api:app --reload` (API), `python -m retail_pipeline.legacy_churn` (churn score; do not run it live, it writes `churn_scores.csv`).

Then:

```text
run the unit tests and tell me whether they pass
```

Claude asks permission to run `pytest` (or not, if the project's `allow` rule covers it — a good opportunity to introduce the permissions section).

**The wow moment (5 min): from a question to a working app.** Prerequisite: `pip install -e ".[app]"` done before the session (the install script does it), and the warehouse built.

```text
Build a one-page Streamlit app app/demo.py on data/retail.duckdb (open it read-only):
monthly revenue in EUR (non-cancelled orders from staging.stg_orders, converted with
FX_TO_EUR from src/retail_pipeline/config.py, future dates excluded), as a bar chart,
with a segment filter. Then run it with streamlit run app/demo.py.
```

Accept the edits and the `streamlit run` command; the page opens in the browser at http://localhost:8501 in one or two minutes. Comment live: Claude read the schema and the config on its own, wrote the file, ran it. Then ask the room: **"is the figure right?"** Nobody knows yet. That is the whole training: everyone builds a version of this in Exercise 2.3, then tests it in Exercise 3.2. Reference: total revenue 5,737,254 EUR (18,095 orders). Then add the twist: the API that the CRM uses answers `GET /kpis` with **7,227,658.50 EUR for 22,796 orders**. Same KPI, two numbers, and the API is wrong (it reads the duplicated `fct_orders`, counts cancelled and future-dated orders, and ignores currencies): participants see it themselves in Exercise 1.1 and fix it in half-day 3. Stop the app with `Ctrl+C` and delete `app/demo.py` (`!git clean -fd app` or just ask Claude).

### Trainer notes

- Frequent question: "which model is running behind the scenes?" → `/model` lets you choose (Opus for complex reasoning, Sonnet by default for most coding tasks, Haiku for simple, fast tasks). We come back to costs in half-day 4.
- Do not promise that the agent "understands" the business: it infers from what it reads. Hence the importance of `CLAUDE.md` (after the break).

---

## 0:50 — 1.2 Installation, configuration, permissions (30 min)

### Installation (reminder: normally done beforehand)

```bash
# macOS, Linux, WSL (native install recommended, automatic updates)
curl -fsSL https://claude.ai/install.sh | bash
# Windows PowerShell
irm https://claude.ai/install.ps1 | iex
# Alternatives: brew install --cask claude-code   |   winget install Anthropic.ClaudeCode
claude --version
```

On native Windows, Git for Windows is recommended (otherwise Claude Code uses PowerShell as its shell). WSL does not need it.

Sign-in happens on the first launch of `claude`: Claude account (Pro, Max, Team, Enterprise), Claude Console (API), or cloud provider (Amazon Bedrock, Google Cloud, Microsoft Foundry).

### Essential commands (on the cheat sheet)

| Command | Effect |
| --- | --- |
| `claude` / `claude "task"` | Interactive session (with a first prompt) |
| `claude -p "question"` | Non-interactive (*headless*) mode: answers then exits — the basis for automation (half-days 3/4) |
| `claude -c` / `claude -r` | Resume the last conversation / pick a conversation |
| `/help`, `/` | List of available commands and skills |
| `/clear` | Start again from an empty context |
| `/model`, `/effort` | Choose the model and the thinking level |
| `/usage`, `/context` | Consumption and context window usage |
| `Esc` | Interrupt Claude; `Esc` ×2 or `/rewind`: go back to a checkpoint |
| `Shift+Tab` | Cycle through the permission modes |
| `@path/file` | Reference a file in the prompt |
| `!command` | Run a shell command yourself |

### Permission modes

| Mode | What runs without asking | Use |
| --- | --- | --- |
| `default` ("Manual") | Reads only | Discovery, sensitive client code — **the training mode** |
| `acceptEdits` | Reads + file edits + common file commands in the folder | Iterating on code you review as you go |
| `plan` | Reads (exploration), no modifications | Analyse and plan before touching the code |
| `auto` | Everything, with a background safety classifier | Long tasks, if available and allowed |
| `dontAsk` | Reads + pre-approved tools; everything else is denied | CI and locked-down scripts |
| `bypassPermissions` | Everything | **Only** in an isolated container or VM (virtual machine) |

Points to stress:
- `deny` rules apply **in every mode**, including `bypassPermissions`.
- Writes to `.git`, `.claude`, `.mcp.json`… are never auto-approved (except in `bypassPermissions`).

### Demo: the repository's configuration files

Open [`.claude/settings.json`](../.claude/settings.json) and read it with the room:

- `allow`: pytest, ruff, local dbt, read-only git → no friction on safe actions;
- `ask`: `git commit`, `git push`, dbt on the Snowflake target → human confirmation;
- `deny`: reading `.env` and credential profiles, modifying `data/raw/`, `curl`/`wget`.

Priority order of settings: **managed** (enforced by IT) > command line > `.claude/settings.local.json` (personal, not committed) > `.claude/settings.json` (team, committed) > `~/.claude/settings.json` (user).

Live demonstration: `read the .env file` → refused. This is the first building block of the security part (half-day 4).

---

## 1:20 — Exercise 1.1: first contact with RetailCo (30 min)

See the exercise sheet. Goal: **everyone** has a working session, has seen Claude read, execute and answer about the three parts of RetailCo (pipeline and dbt, `api.py`, `legacy_churn.py`), has called the API at http://127.0.0.1:8000/docs (`GET /kpis` returns 7,227,658.50, keep it for later), and has met a permission request.

Walk the room: unblock failed installations first. After 20 min, have 2 or 3 people share their answers to "what surprised you?".

---

## 2:05 — 2.1 Writing effective instructions (30 min)

### Key messages

A good prompt for an agent is not an incantation, it is **a good Jira ticket**: context, goal, constraints, definition of done.

| Principle | Bad | Good |
| --- | --- | --- |
| Be specific | "fix the bug" (data) | "in `transform.clean_orders`, duplicate orders keep the old version: keep the one with the most recent `updated_at`" |
| Point to files | "look at the API" (backend) | "look at the `/kpis` route in `@src/retail_pipeline/api.py`" |
| Give a verification criterion | "evaluate the churn model" (data science) | "report the AUC on a later date than training, next to recency alone as a baseline" |
| Give an example | "format the KPIs" (front-end) | "`5737254.16` is shown as `€5,737,254`" |
| Set constraints | — (backend) | "without adding a dependency", "same JSON fields in the `/kpis` response", "parameterised SQL only" |
| One task at a time | "build the dbt models and the docs and the tests" (data) | staging model, then mart, then tests: three requests, with verification between each |
| Let it explore first | "improve the churn score" (data science) | "read `legacy_churn.py` and explain how the label and the features are built, do not modify anything" |

Formula to remember: **Context → Goal → Constraints → Verification**.

Other levers:
- paste a full error or a screenshot rather than paraphrasing it;
- ask Claude to **ask you questions** before starting when the need is vague ("interview me about what is missing");
- correct early: `Esc` as soon as the direction is wrong, rather than letting it finish.

### Exercise 1.2 (15 min, built in)

Participants read a worked example on the pipeline (`Add tests.` rewritten, which exposes a real bug: `parse_amount('1 234,50')` returns `None`), read 2 more weak prompts with their ready-made rewritten versions — **A, backend**: four `TestClient` tests on the API with a fixture DuckDB (two fail: `/customers/C1` leaks name and email, the injection `x' or '1'='1` returns every order); **B, data science**: an honest review of `legacy_churn.py` (its label is `days_since_last > 90` and `days_since_last` is a feature, so `days_since_last` alone has AUC 1.0; 83 customers have a negative recency because of orders dated 2031) — (participants do not know the project yet, so they are not asked to write prompts from scratch), then test **one** of them both ways, resetting with `/clear` + `!git checkout .` + `!git clean -fd` between runs, and note the number of actions and whether the result was the one wanted. Debrief: have the best prompt in the room read aloud.

---

## 2:35 — 2.2 Context: window, `CLAUDE.md`, memory (25 min)

### The context window

Everything Claude "knows" during a session fits in its context window: system instructions, `CLAUDE.md`, history, contents of files read, command outputs. It is large, but:
- the fuller it gets, the more each exchange costs (everything is sent again with every request);
- old, off-topic information dilutes attention.

Habits to adopt:

| Habit | When |
| --- | --- |
| `/context` | See what fills the window |
| `/clear` | Between two unrelated tasks (free) — `/rename` first to find the session again |
| `/compact instruction` | Summarise a long session while keeping the essentials (e.g. `/compact keep the modified files and the test results`) |
| Subagents | Delegate verbose tasks (search, logs): only the summary comes back (half-day 3) |

### `CLAUDE.md`: the project's memory

Every session starts blank. `CLAUDE.md` is a Markdown file **loaded automatically at startup** that provides permanent instructions.

| Location | Scope | Committed? |
| --- | --- | --- |
| Company policy (`/etc/claude-code/CLAUDE.md` on Linux…) | The whole organisation, enforced by IT | — |
| `~/.claude/CLAUDE.md` | You, all your projects | No |
| `./CLAUDE.md` (or `./.claude/CLAUDE.md`) | The project, the whole team | **Yes** |
| `./CLAUDE.local.md` | You, this project (add to `.gitignore`) | No |
| `subfolder/CLAUDE.md` | Loaded when Claude works in that subfolder | Yes |
| `.claude/rules/*.md` with `paths:` | Loaded only for matching files | Yes |

All files found are **concatenated** (no replacement). A file can import another with `@path/file`.
There is also an **automatic memory** that Claude writes itself from your corrections; `/memory` lets you view and edit everything.

**What goes in `CLAUDE.md`**: what Claude cannot guess by reading the code.
- exact build/test commands;
- business pitfalls, one per stack: "an order can have 2 payments" (data), "no name or email leaves the API, SQL is parameterised" (backend), "features only from before the reference date, validate on a later date" (data science);
- team conventions (dbt naming, commit format);
- prohibitions ("never run dbt on prod").

**What does not belong there**: a description of every file (Claude can read), long and rare procedures (→ skills, half-day 3), rules that must be **guaranteed** (→ `deny` permissions or hooks: `CLAUDE.md` is context, not a constraint).
Aim for **fewer than 200 lines**; beyond that, adherence drops and cost rises.

### Demo (5 min)

Open `.claude/rules/`: one rule file per stack. [`dbt.md`](../.claude/rules/dbt.md) (dbt files: grain, `unique` + `not_null`, aggregate payments before joining), [`api.md`](../.claude/rules/api.md) (`api.py`, `app/`, API and dashboard tests: parameterised SQL, no personal data, one revenue definition, `TestClient` on a fixture DuckDB) and [`ml.md`](../.claude/rules/ml.md) (`churn_model.py`, `legacy_churn.py`: features before `as_of`, time-based validation, baseline and seeds, AUC above 0.9 = leakage alarm). Thanks to `paths:`, each file enters the context only when Claude works on a matching file. Live: ask "explain the `/kpis` route in api.py", then `/memory` or `/context`: `api.md` is now loaded, `dbt.md` and `ml.md` are not. Zero tokens spent on model rules while someone works on the API.

---

## 3:00 — Exercise 1.3: write the project's `CLAUDE.md` (30 min)

1. `/init` generates a first version from the code.
2. Participants compare it with the ready-made `CLAUDE.md` printed in the exercise sheet and spot the **business pitfalls** `/init` missed, checking one per part: French amounts in the data, f-string SQL and personal data in `api.py`, the leaking label in `legacy_churn.py`.
3. They replace their file with the ready-made one, then test after `/clear` with one question per part: "how should I join payments to orders?", "add a city filter to /kpis", "how should I validate a new churn model?".
4. They create the example `CLAUDE.local.md` and check that Git ignores it.

The ready-made file in the sheet is the English version of [`solutions/CLAUDE.md`](../solutions/CLAUDE.md). The point is not to write it from scratch, but to see that `/init` does not find the business pitfalls on its own.
The pitfalls listed in the solution are exactly the bugs hunted later (data in Exercise 3.1, API in Exercise 3.2, churn in Exercises 2.4 and 3.3): this is intentional, and we will come back to it.

---

## 3:30 — 2.3 Plan Mode and decomposition (20 min)

### Key messages

Plan Mode (`Shift+Tab` until "plan", or `claude --permission-mode plan`): Claude **explores and proposes a plan without modifying anything**. You approve, amend or reject before any write.

Recommended workflow for any non-trivial task: **Explore → Plan → Implement → Verify → Commit**.

- Explore: "read X and Y, explain how it works, do not modify anything".
- Plan: Plan Mode, a step-by-step plan with impacted files and planned tests. Add "think deeply" for complex topics.
- Implement: leave Plan Mode, step by step, verifying after each step.
- Verify: tests, `dbt build`, review the diff.

Decompose: one task = one verifiable result. A 15-step plan is split into 3 sessions with `/clear` between them, the plan being saved in a file (`PLAN.md`).

### Exercise 1.4 (15 min)

Add to the pipeline a `--since YYYY-MM-DD` option that loads only orders after a given date. **Plan Mode is mandatory**, and the plan must be approved by your buddy before implementation.

---

## 3:50 — Quiz and wrap-up (10 min)

**Quiz (6 min)**: the 8 questions in [questionnaire/quizzes.xlsx](../questionnaire/quizzes.xlsx) (one sheet per half-day), answered individually. Then give the answers ([solutions/quiz-answers.xlsx](../solutions/quiz-answers.xlsx)) and use the most-missed question to open the wrap-up.

Have the room state the 3 ideas they retain. Complete with:
1. the agent acts → permissions and review;
2. context = quality and cost → short `CLAUDE.md`, `/clear` often;
3. Plan Mode before coding.

**For half-day 2**: keep your `CLAUDE.md`; those who wish read one legacy file **without Claude** and note what looks suspicious: the query [`sql/legacy/customer_ltv.sql`](../sql/legacy/customer_ltv.sql) (data), the `/kpis` route of [`api.py`](../src/retail_pipeline/api.py) (backend) or [`legacy_churn.py`](../src/retail_pipeline/legacy_churn.py) (data science).
