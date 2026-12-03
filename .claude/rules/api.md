---
paths:
  - "src/retail_pipeline/api.py"
  - "app/**/*.py"
  - "tests/test_api.py"
  - "tests/test_dashboard.py"
---

# API and app rules (loaded only when Claude works on the API or the Streamlit app)

- SQL is always parameterised (`?` placeholders); never put a request value in an f-string.
- No personal data leaves the API or reaches the screen: no name, no email.
- Revenue = non-cancelled orders, converted to EUR (`amount × FX_TO_EUR[currency]`), future-dated orders left out; same definition in the API and the dashboard.
- The warehouse is opened read-only.
- Every endpoint has a `TestClient` test on a small fixture DuckDB, never on `data/retail.duckdb`.
