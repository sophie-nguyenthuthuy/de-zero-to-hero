-- Tỉ lệ huỷ/hoàn theo tháng (cấp đơn hàng).
with orders as (
    select * from {{ ref('fct_orders') }}
)

select
    order_month,
    count(*)                                                       as n_orders,
    count(case when order_status = 'cancelled' then 1 end)         as n_cancelled,
    count(case when order_status = 'returned' then 1 end)          as n_returned,
    round(
        count(case when order_status in ('cancelled', 'returned') then 1 end)
        * 1.0 / count(*), 4
    )                                                              as cancel_return_rate
from orders
group by 1
order by 1
