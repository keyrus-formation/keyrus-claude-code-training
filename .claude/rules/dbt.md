---
paths:
  - "dbt_project/**/*.sql"
  - "dbt_project/**/*.yml"
---

# dbt rules (loaded only when Claude works on dbt files)

- Always `ref()` / `source()`, never a hard-coded table name.
- Every new fact table states its grain in its `description` and has a `unique` + `not_null` test on its key.
- Aggregate child tables (payments, lines) before joining them to a coarser grain.
- SQL portable across DuckDB / Snowflake: go through the macros in `dbt_project/macros/`.
- Validation command: `cd dbt_project && DBT_PROFILES_DIR=. dbt build --select <model>+`.
