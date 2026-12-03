-- Orders fact table: one row per order (grain = order_id).
-- TRAINER NOTE: contains a deliberate join bug (HD3 exercise).
with orders as (
    select * from {{ ref('stg_orders') }}
),

payments as (
    select * from {{ ref('stg_payments') }}
)

select
    o.order_id,
    o.customer_id,
    o.order_ts,
    o.channel,
    o.status,
    o.currency,
    o.total_amount,
    p.amount                         as paid_amount,
    p.amount >= o.total_amount       as is_fully_paid
from orders o
left join payments p on p.order_id = o.order_id
