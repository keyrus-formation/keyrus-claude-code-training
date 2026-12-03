---
name: dbt-model
description: Creates or refactors a dbt model following Keyrus conventions (staging → marts, tests, documentation). Use when the user asks to create, migrate or refactor a dbt model or to convert a legacy SQL query into dbt.
argument-hint: "[model_name] [description of the need]"
allowed-tools: Read Grep Glob Edit Write Bash(dbt parse *) Bash(dbt build *) Bash(dbt compile *)
---

# Create a dbt model (Keyrus conventions)

Need: $ARGUMENTS

## Steps

1. **Understand the grain.** Before writing any SQL, state the model's grain in one sentence
   ("one row per …") and the primary key. If the need is ambiguous, ask.
2. **Reuse what exists.** Look for existing `stg_*` models in `dbt_project/models/staging/`
   and macros in `dbt_project/macros/` (e.g. `parse_amount`). Never re-read a raw source
   from a mart: always go through `ref('stg_…')`.
3. **Write the model** in the right folder:
   - `staging/stg_<source>.sql`: typing, renaming, deduplication. Materialization `view`.
   - `marts/fct_<process>.sql` or `marts/dim_<entity>.sql`: business logic. Materialization `table`.
   - Style: named CTEs (`with source as (…), renamed as (…)`), final `select *`, lower-case keywords,
     one column per line, no `select *` on a raw source.
   - Portability: the SQL must run on DuckDB **and** Snowflake. Use the macros or `{% if target.type == 'snowflake' %}`
     for functions that differ (`try_to_number` vs `try_cast`, `datediff`, etc.).
4. **Aggregate before joining.** Any "child" table (payments, order lines) joined to a model with a coarser
   grain is first aggregated to the target grain, to avoid *fan-out*.
5. **Test** in the folder's YAML (`_marts.yml` / `_staging.yml`):
   - `unique` + `not_null` on the primary key (mandatory),
   - `relationships` to the dimensions,
   - `accepted_values` on categorical columns,
   - a singular test in `dbt_project/tests/` for each non-trivial business rule.
6. **Document**: the model's `description` (with the grain) and the computed columns.
7. **Validate**: `cd dbt_project && DBT_PROFILES_DIR=. dbt build --select <model>+` and fix until everything passes.
8. **Report back**: summarise the grain, the tests added and the `dbt build` result.
