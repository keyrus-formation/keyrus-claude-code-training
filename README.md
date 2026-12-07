# Claude Code Training for Data Consultants — Keyrus

A **4 half-day** training (a half-day is either a morning or an afternoon) on using Claude Code across a data team's three kinds of work: **data engineering**, **data science**, and **backend + front-end** code.

The training runs on one sample project, **RetailCo**: a fictional retailer with deliberately messy sales data. It ships with three parts, each with its own deliberate flaws, and every half-day gives each part about a third of the examples, demos and exercises:

| Topic | Shipped (with flaws) | What participants build | Where |
| --- | --- | --- | --- |
| Data engineering | Python pipeline + dbt (DuckDB, Snowflake optional), a legacy Snowflake query | dbt models, pipeline bug fixes, the at-risk customers table | `src/retail_pipeline/`, `dbt_project/` |
| Backend + front-end | the RetailCo API (FastAPI) used by the CRM | API fixes and tests, a Streamlit sales dashboard, a retention page | `src/retail_pipeline/api.py`, `app/dashboard.py` |
| Data science | a legacy churn score ("AUC 1.0") | a churn model validated over time, compared with a business rule | `src/retail_pipeline/legacy_churn.py`, `churn_model.py` |

| You are… | Start with |
| --- | --- |
| **Trainer** | [`docs/README.md`](docs/README.md): objectives, schedule, timed guide for each half-day, preparation, assessment |
| **Participant** | The "Installation" section below, then the exercise sheets in [`exercises/`](exercises) |

## Training breakdown: 4 half-days, 9 themes

Each half-day lasts **4 hours**. The start time is up to the organiser; all timings are given as elapsed time from the start (0:00 to 4:00).

| Half-day | Themes | Content | Timed guide | Slides |
| --- | --- | --- | --- | --- |
| **1** | **1 – 2** | 1. Claude Code fundamentals<br>2. Prompting & context engineering | [Half-day 1](docs/01-half-day-1.md) | [1-fundamentals-prompting-context.pptx](slides/1-fundamentals-prompting-context.pptx) |
| **2** | **3 – 4** | 3. Code exploration<br>4. AI-assisted development: data, models, apps | [Half-day 2](docs/02-half-day-2.md) | [2-code-exploration-data-development.pptx](slides/2-code-exploration-data-development.pptx) |
| **3** | **5 – 6** | 5. Testing, debugging & quality<br>6. Integrations (MCP, Skills, hooks) and automation | [Half-day 3](docs/03-half-day-3.md) | [3-testing-quality-integrations.pptx](slides/3-testing-quality-integrations.pptx) |
| **4** | **7 – 8, then 9** | 7. Delivery (Git, CI/CD, reviews)<br>8. Security, governance, costs<br>9. **End-to-end case study** (closing) | [Half-day 4](docs/04-half-day-4.md) | [4-delivery-security-costs-case-study.pptx](slides/4-delivery-security-costs-case-study.pptx) |

### What the trainer guide contains ([`docs/`](docs/README.md))

- **A minute-by-minute plan** for each half-day (4 hours): key messages, demo scripts, trainer notes. Times are given as elapsed time from the start of the session.
- [Preparation checklist](docs/00-preparation.md)
- A one-page [cheat sheet](docs/annexes/cheat-sheet.md)
- A 10-question quiz and the [case study grading grid](docs/annexes/evaluation.md)
- [Trainer FAQ](docs/annexes/trainer-faq.md)

---

## RetailCo — the running project

A small, realistic data project (Python + DuckDB/Snowflake + dbt) used throughout the 4 half-days.
It **deliberately** contains technical debt and bugs: it is the playground for the exercises.

## Installation (15 min, to do before the first session)

```bash
# 1. Claude Code (macOS / Linux / WSL) — Windows: irm https://claude.ai/install.ps1 | iex
curl -fsSL https://claude.ai/install.sh | bash
claude --version

# 2. Project
git clone https://github.com/keyrus-formation/keyrus-claude-code-training && cd keyrus-claude-code-training
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,app,ds,api]" # + ",snowflake" inside the brackets if you use Snowflake
cp .env.example .env

# 3. Data + local warehouse
python scripts/generate_data.py
python -m retail_pipeline.pipeline
cd dbt_project && DBT_PROFILES_DIR=. dbt build ; cd ..
```

On **Windows PowerShell**, steps 2 and 3 are (one command per line, no `&&`):

```powershell
git clone https://github.com/keyrus-formation/keyrus-claude-code-training
cd keyrus-claude-code-training
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass   # allows Activate.ps1 in this window only
.venv\Scripts\Activate.ps1
pip install -e ".[dev,app,ds,api]"
Copy-Item .env.example .env
python scripts/generate_data.py
python -m retail_pipeline.pipeline
cd dbt_project; $env:DBT_PROFILES_DIR = "."; dbt build; cd ..
```

Your prompt then starts with `(.venv)`. In every new PowerShell window, re-run the `Set-ExecutionPolicy` and `Activate.ps1` lines.
If your IT policy still blocks activation, skip those two lines and prefix commands with `.venv\Scripts\`, e.g. `.venv\Scripts\python.exe -m pip install -e ".[dev,app,ds,api]"`.

The names in brackets are optional groups of packages: `dev` = test, lint and dbt tools; `app` = Streamlit (the dashboard exercises); `ds` = scikit-learn (the churn model exercises); `snowflake` = the Snowflake connectors.

`dbt build` must finish with **1 failing test** (`unique_fct_orders_order_id`): this is expected,
it is the subject of an exercise. Useful tools: `jq` (used by the hooks), `uv` (dbt MCP server), `gh`.

### What the settings and data steps do

These three lines prepare the project's settings file, then create the sample data and load it into a local database.

**1. `cp .env.example .env`** (PowerShell: `Copy-Item .env.example .env`)

- This copies the template file `.env.example` to a new file named `.env`.
- `.env` holds your personal settings, mainly Snowflake credentials. The template is committed to Git, while your own `.env` stays private, and the training's hooks block Claude from reading it.
- If you aren't using Snowflake, you can leave it as it is.
- The Python code doesn't load `.env` by itself. It reads the Snowflake settings from environment variables, so this file only matters for the optional Snowflake part.

**2. `python scripts/generate_data.py`**

- This creates the fictional RetailCo data as CSV files in `data/raw/`: customers, orders, order lines, payments and products.
- The data is deliberately imperfect. It has duplicates, French-style amounts (`1 234,50`), missing values, future dates and negative amounts. That is the material for the data-quality and debugging exercises.

**3. `python -m retail_pipeline.pipeline`**

- This runs the project's Python pipeline: read the CSVs, then clean them, then run quality checks, then load them into a local DuckDB database file (`data/retail.duckdb`).
- `-m` means "run this Python module". It works because the earlier `pip install -e` step made the package available.
- After this step, dbt has a database to build its models on, which is the next line of the README.

## Structure

| Path | Content |
| --- | --- |
| `data/raw/` | Generated source CSVs (customers, orders, lines, payments, products) — write-protected |
| `src/retail_pipeline/` | Python pipeline: extract → transform → quality → load |
| `src/retail_pipeline/legacy_report.py` | Slow legacy report (Exercise 1.2 and the half-day 2 bonus) |
| `src/retail_pipeline/api.py` | RetailCo API (FastAPI): `/health`, `/orders/{id}`, `/customers/{id}`, `/kpis`. Run `uvicorn retail_pipeline.api:app --reload`, open http://127.0.0.1:8000/docs |
| `src/retail_pipeline/legacy_churn.py` | Legacy churn score left by a former data scientist: slow, barely tested, "AUC 1.0" |
| `src/retail_pipeline/churn_model.py` | Churn model (scikit-learn) — **built during the training** (Exercises 2.4, 3.3, 4.2) |
| `sql/legacy/` | Legacy Snowflake query to migrate to dbt |
| `dbt_project/` | Staging and marts models, DuckDB (`dev`) and Snowflake (`snowflake`) targets |
| `tests/` | pytest tests, green… but incomplete: 4 on the pipeline, 2 on the API, 2 on the legacy churn score |
| `app/` | Streamlit sales dashboard — **built during the training** (Exercises 2.3, 3.2, 4.2) |
| `showcase/` | The finished application, for the trainer's opening demo: `streamlit run showcase/app.py` (extras `app,ds,api`) builds its own warehouse with the solutions, serves the API on port 8765 and opens the dashboard and the retention page |
| `.claude/` | Team-shared permissions, hooks, skills, subagent and rules |
| `.mcp.json.example` | dbt and Snowflake MCP servers (copy to `.mcp.json`) |
| `.github/workflows/` | CI (lint, tests, dbt) and Claude Code GitHub Actions integration |
| `exercises/` | Exercise sheets, per half-day |
| `solutions/` | Solutions (hand out only at the end of the session), including the Streamlit app (`solutions/app/`) and the churn model |
| `docs/` | Trainer guide, cheat sheet, quiz, FAQ |
| `slides/` | PowerPoint decks (one per half-day), edited directly in PowerPoint; `build_*.py` are the historical generators, not to be rerun |
| `snowflake/` | Script that creates the training Snowflake environment |

## Reference commands

```bash
pytest -q                                              # unit tests
ruff check src tests                                   # lint
python -m retail_pipeline.pipeline                     # load data/raw into DuckDB
cd dbt_project && DBT_PROFILES_DIR=. dbt build         # dbt models + tests (DuckDB)
DBT_TARGET=snowflake dbt build                          # same on Snowflake
```

The RetailCo API runs in a **second terminal** (it keeps running), once dbt has built the warehouse:

```bash
uvicorn retail_pipeline.api:app --reload               # then open http://127.0.0.1:8000/docs
python -m retail_pipeline.legacy_churn                 # legacy churn score (prints its AUC)
```
