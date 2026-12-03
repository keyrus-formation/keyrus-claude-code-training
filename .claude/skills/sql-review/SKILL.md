---
name: sql-review
description: Reviews a SQL query or dbt model and flags logic bugs, Snowflake performance problems and deviations from conventions. Use when the user asks to review, audit or optimize SQL.
argument-hint: "[file.sql]"
disable-model-invocation: true
---

# SQL review

File to review: $ARGUMENTS

Recent diff on this file:
!`git diff HEAD -- $ARGUMENTS 2>/dev/null | head -200`

Check, in this order, and each time quote the line concerned:

1. **Correctness**: grain of the result, join *fan-out*, `left join` filtered in the `where`
   (which turns it into an `inner join`), `count(*)` vs `count(distinct)`, `null` handling
   (`<>` excludes nulls), deduplication (most recent version?), time zones.
2. **Snowflake performance**: correlated subqueries, `select *` on large tables,
   functions on filtered columns (prevents pruning), useless `order by`, `distinct` hiding a join bug,
   non-equi joins.
3. **Readability**: named CTEs, explicit aliases, no magic numbers, comments on business rules.
4. **Security**: no hard-coded credentials, no personal data exposed needlessly.

Output a table `severity | line | problem | proposed fix`, then the corrected query.
Do not modify the file without explicit agreement.
