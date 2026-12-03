-- Orders fact table. Grain: one row per order (order_id).
with orders as (
    select * from {{ ref('stg_orders') }}
),

-- Aggregate to the order grain BEFORE joining: an order can have 2 payments
payments_per_order as (
    select
        order_id,
        sum(amount)  as paid_amount,
        count(*)     as payment_count
    from {{ ref('stg_payments') }}
    group by order_id
)

select
    o.order_id,
    o.customer_id,
    o.order_ts,
    o.channel,
    o.status,
    o.currency,
    o.total_amount,
    coalesce(p.paid_amount, 0)                as paid_amount,
    coalesce(p.payment_count, 0)                as payment_count,
    coalesce(p.paid_amount, 0) >= o.total_amount as is_fully_paid
from orders o
left join payments_per_order p on p.order_id = o.order_id
