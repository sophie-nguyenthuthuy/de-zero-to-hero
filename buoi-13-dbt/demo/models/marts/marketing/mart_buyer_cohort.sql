-- Cohort người mua: theo tháng đăng ký (cohort) x tháng mua hàng,
-- đếm số người mua hoạt động và GMV. Dùng phân tích retention.
with buyers as (
    select buyer_id, signup_month from {{ ref('dim_buyer') }}
),

orders as (
    select
        buyer_id,
        order_month,
        order_amount_vnd,
        is_completed
    from {{ ref('fct_orders') }}
    where is_completed
)

select
    b.signup_month                                       as cohort_month,
    o.order_month,
    date_diff('month', b.signup_month, o.order_month)    as months_since_signup,
    count(distinct o.buyer_id)                           as n_active_buyers,
    sum(o.order_amount_vnd)                              as gmv_vnd
from buyers b
inner join orders o on b.buyer_id = o.buyer_id
where o.order_month >= b.signup_month
group by 1, 2, 3
order by 1, 2
