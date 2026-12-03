---
name: data-quality-audit
description: Audits the quality of a data table or file (nulls, duplicates, out-of-domain values, future dates, referential integrity) and proposes tests. Use when the user asks to profile, audit or check the quality of a dataset.
argument-hint: "[table or file]"
context: fork
agent: Explore
---

# Data quality audit

Target: $ARGUMENTS

You work **read-only**. Never display more than 20 rows of raw data:
customer data is confidential, prefer aggregates (counts, min/max, distributions).

## Profiling

For each column, compute with DuckDB (`python -c "import duckdb; …"` on `data/retail.duckdb`
or directly on the CSV with `read_csv_auto`):
- inferred type, number of null or empty values, number of distinct values;
- for numerics: min, max, number of negative values;
- for dates: min, max, number of dates in the future;
- for text: unusual formats (e.g. amounts like `1 234,50`, upper-case emails).

## Business checks

- uniqueness of the presumed key (and if there are duplicates: are they exact copies or successive versions?);
- referential integrity towards related tables;
- consistency across tables (e.g. sum of payments vs order amount).

## Output

A Markdown table: `column | problem | row count | severity (blocking / to watch) | proposed test`,
then the matching dbt YAML (`data_tests`) or Python functions (`retail_pipeline/quality.py`).
