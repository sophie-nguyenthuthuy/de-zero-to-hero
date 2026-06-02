-- Chiều người mua.
select
    buyer_id,
    buyer_name,
    city,
    signup_at,
    date_trunc('month', signup_at)   as signup_month
from {{ ref('stg_buyers') }}
