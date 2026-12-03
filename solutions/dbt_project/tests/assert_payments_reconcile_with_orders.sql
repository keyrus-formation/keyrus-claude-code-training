-- Singular test: the amount paid in fct_orders must equal the sum of the raw payments.
-- Catches any reintroduced fan-out or lost rows. Returns a row on failure.
with fact as (
    select sum(paid_amount) as total from {{ ref('fct_orders') }}
),
src as (
    select sum(amount) as total from {{ ref('stg_payments') }}
)
select fact.total as fact_total, src.total as source_total
from fact, src
where abs(fact.total - src.total) > 0.01
