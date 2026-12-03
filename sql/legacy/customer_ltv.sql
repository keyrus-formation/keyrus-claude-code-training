-- Customer lifetime value (LTV) — legacy Snowflake query, run every night.
-- Known problems: slow (correlated subqueries), suspected double counting,
-- nobody knows why the 'VIP' filter is there.
-- Material for the HD2 (refactoring into a dbt model) and HD3 (debugging) exercises.

SELECT
    c.customer_id,
    UPPER(c.first_name) || ' ' || UPPER(c.last_name) AS customer_name,
    c.segment,
    (SELECT COUNT(*) FROM raw.orders o WHERE o.customer_id = c.customer_id) AS order_count,
    (SELECT SUM(TRY_TO_NUMBER(REPLACE(o.total_amount, ',', '.'), 12, 2))
       FROM raw.orders o
      WHERE o.customer_id = c.customer_id
        AND o.status <> 'cancelled') AS total_revenue,
    (SELECT SUM(p.amount)
       FROM raw.orders o
       JOIN raw.payments p ON p.order_id = o.order_id
      WHERE o.customer_id = c.customer_id) AS total_paid,
    (SELECT MAX(o.order_ts) FROM raw.orders o WHERE o.customer_id = c.customer_id) AS last_order_ts,
    DATEDIFF('day', (SELECT MAX(o.order_ts) FROM raw.orders o WHERE o.customer_id = c.customer_id),
             CURRENT_DATE()) AS days_since_last_order
FROM raw.customers c
WHERE c.segment IN ('B2C', 'B2B', 'VIP')
ORDER BY total_revenue DESC NULLS LAST;
