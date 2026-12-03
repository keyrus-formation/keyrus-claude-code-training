---
paths:
  - "src/retail_pipeline/churn_model.py"
  - "src/retail_pipeline/legacy_churn.py"
  - "tests/test_churn_model.py"
---

# Model rules (loaded only when Claude works on the churn model)

- Features use only data strictly before the reference date (`as_of`); the label uses only data after it.
- Validate over time: train at one date, test at a later one. Never a random split.
- Always report a simple baseline next to the model (recency alone) and fix random seeds.
- A suspiciously high score (AUC above 0.9 on churn) is a leakage alarm, not a success.
- Scores files carry `customer_id` only: no name, no email.
