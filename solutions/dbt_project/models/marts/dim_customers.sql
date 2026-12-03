-- Customer dimension enriched with customer lifetime value (migration of sql/legacy/customer_ltv.sql).
-- Grain: one row per customer (customer_id).
-- Accepted differences vs the legacy query (validated with the business):
--   * order_count now excludes cancelled orders (consistent with total_revenue);
--   * total_paid is no longer inflated by multiple order versions (stg_orders deduplicated);
--   * amounts in the '1 234,50' format are no longer lost (parse_amount macro).
with customers as (
    select * from {{ ref('stg_customers') }}
),

orders as (
    select * from {{ ref('fct_orders') }}
    where status <> 'cancelled'
),

customer_orders as (
    select
        customer_id,
        count(*)            as order_count,
        sum(total_amount)   as total_revenue,
        sum(paid_amount)    as total_paid,
        max(order_ts)       as last_order_ts
    from orders
    group by customer_id
)

select
    c.customer_id,
    upper(c.first_name) || ' ' || upper(c.last_name)  as customer_name,
    c.segment,
    c.city,
    coalesce(o.order_count, 0)                           as order_count,
    coalesce(o.total_revenue, 0)                       as total_revenue,
    coalesce(o.total_paid, 0)                          as total_paid,
    o.last_order_ts,
    {{ dbt.datediff('o.last_order_ts', 'current_date', 'day') }} as days_since_last_order
from customers c
left join customer_orders o on o.customer_id = c.customer_id
