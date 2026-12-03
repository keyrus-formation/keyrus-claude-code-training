---
paths:
  - "src/**/*.py"
  - "tests/**/*.py"
---

# Python rules

- Python 3.10+, type hints on every public function, docstrings in English.
- pandas: no `iterrows()` or `apply(axis=1)` on more than a few thousand rows; vectorise or go through DuckDB.
- Every bug fix comes with a regression test in `tests/` that fails before the fix.
- No `print` in `src/`: use `logging`.
