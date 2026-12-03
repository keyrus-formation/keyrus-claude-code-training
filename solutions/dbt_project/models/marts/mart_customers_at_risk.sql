-- Customers at risk of churning (HD4 case study).
-- Grain: one row per customer (customer_id), all customers.
-- Business rule: no non-cancelled order for > 90 days (> 60 for VIPs)
-- AND at least 2 non-cancelled orders in the 365 days before as_of_date.
{% set as_of_date = var('as_of_date', '2026-09-01') %}

with customers as (
    select * from {{ ref('stg_customers') }}
),

orders as (
    select
        customer_id,
        order_id,
        cast(order_ts as date) as order_date,
        total_amount
    from {{ ref('fct_orders') }}
    where status in ('delivered', 'shipped', 'returned')
      and cast(order_ts as date) <= cast('{{ as_of_date }}' as date)   -- ignores future dates
),

per_customer as (
    select
        customer_id,
        max(order_date) as last_order_date,
        count(case when order_date > cast('{{ as_of_date }}' as date) - interval '365 days'
                   then order_id end)                              as orders_last_12m,
        sum(case when order_date > cast('{{ as_of_date }}' as date) - interval '365 days'
                 then total_amount else 0 end)                     as revenue_last_12m
    from orders
    group by customer_id
),

scored as (
    select
        c.customer_id,
        c.email,
        c.segment,
        p.last_order_date,
        {{ dbt.datediff('p.last_order_date', "cast('" ~ as_of_date ~ "' as date)", 'day') }} as days_since_last_order,
        coalesce(p.orders_last_12m, 0)   as orders_last_12m,
        coalesce(p.revenue_last_12m, 0)  as revenue_last_12m,
        case when c.segment = 'VIP' then 60 else 90 end as inactivity_threshold_days
    from customers c
    left join per_customer p on p.customer_id = c.customer_id
)

select
    *,
    coalesce(days_since_last_order > inactivity_threshold_days and orders_last_12m >= 2, false)
        as is_at_risk,
    cast('{{ as_of_date }}' as date) as as_of_date
from scored
