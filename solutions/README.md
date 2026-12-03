# Solutions (trainer only)

> **Remove this folder** from the copy handed out to participants (keep a private `trainer` branch),
> and open it to everyone at the end of the training.

Every exercise sheet now ends each exercise with an explained solution; the files below are the full versions.

| File | Exercise |
| --- | --- |
| `CLAUDE.md` | 1.3 — the project's `CLAUDE.md` (copy it to the root) |
| `dbt_project/models/marts/dim_customers.sql` | 2.2 — migration of the LTV query |
| `app/dashboard.py` | 2.3 — sales dashboard; 4.2 milestone 5 — "Customers at risk" section |
| `src/retail_pipeline/churn_model.py` | 2.4 — `build_dataset`; 3.3 — `train`, `evaluate`; 4.2 milestone 4 — `main` (scoring) |
| `src/retail_pipeline/api.py`, `tests/test_api.py` | 3.2 — API fixes (parameterised SQL, EUR revenue, no personal data) and `TestClient` tests on a fixture database; 4.2 milestone 5 — `GET /customers/at-risk` and its 4 tests |
| `src/retail_pipeline/transform.py`, `tests/test_regressions.py` | 3.1 — the 4 bugs and their tests (6 tests fail on the original code) |
| `dbt_project/models/marts/fct_orders.sql`, `_marts.yml` | 3.1 — fan-out fix |
| `tests/test_dashboard.py` | 3.2 — `AppTest` tests on a fixture database |
| `tests/test_churn_model.py` | 3.3 — leakage and label tests |
| `dbt_project/models/marts/mart_customers_at_risk.sql` (+ YAML, singular test) | 4.2 milestone 3 — dbt table |
| `src/retail_pipeline/monthly_report.py` | Bonus HD2 — optimised legacy report (≈ 90 s → 0.2 s, identical result) |
| `src/retail_pipeline/quality.py`, `dbt_project/tests/assert_payments_reconcile_with_orders.sql` | Bonus HD3 — quality checks |
| `src/retail_pipeline/export_at_risk.py`, `tests/test_export_at_risk.py` | Bonus HD4 — pseudonymised CRM export |
| `quiz-answers.xlsx` | Answers to the four half-day quizzes, with explanations, one sheet per half-day |

## Apply all solutions (trainer check)

Needs `pip install -e ".[dev,app,ds,api]"`.

```bash
cp solutions/src/retail_pipeline/*.py src/retail_pipeline/
cp solutions/tests/*.py tests/
mkdir -p app && cp solutions/app/*.py app/
cp solutions/dbt_project/models/marts/* dbt_project/models/marts/
mkdir -p dbt_project/tests && cp solutions/dbt_project/tests/* dbt_project/tests/
pytest -q                                              # 36 passed
python -m retail_pipeline.pipeline
cd dbt_project && DBT_PROFILES_DIR=. dbt build ; cd ..  # PASS=26, 0 errors
python -m retail_pipeline.churn_model                  # test AUC 0.72 vs 0.65 baseline
streamlit run app/dashboard.py                         # 5,737,254 EUR; 525 customers at risk
```
