-- Hiệu suất người bán: GMV, số đơn, AOV, tỉ lệ huỷ/hoàn.
with order_items as (
    select * from {{ ref('fct_order_items') }}
),

-- GMV & số đơn completed theo seller
completed as (
    select
        seller_id,
        count(distinct order_id)    as n_completed_orders,
        sum(line_amount_vnd)        as gmv_vnd
    from order_items
    where is_completed
    group by 1
),

-- Tổng số đơn & số đơn huỷ/hoàn theo seller (mọi trạng thái)
all_orders as (
    select
        seller_id,
        count(distinct order_id)    as n_total_orders,
        count(distinct case when order_status in ('cancelled', 'returned')
                            then order_id end)  as n_cancel_return
    from order_items
    group by 1
)

select
    s.seller_id,
    s.seller_name,
    s.city,
    s.status,
    coalesce(c.n_completed_orders, 0)                              as n_completed_orders,
    coalesce(a.n_total_orders, 0)                                  as n_total_orders,
    coalesce(c.gmv_vnd, 0)                                         as gmv_vnd,
    case when coalesce(c.n_completed_orders, 0) > 0
         then cast(round(c.gmv_vnd * 1.0 / c.n_completed_orders, 0) as bigint)
         else 0 end                                               as aov_vnd,
    coalesce(a.n_cancel_return, 0)                                as n_cancel_return,
    case when coalesce(a.n_total_orders, 0) > 0
         then round(a.n_cancel_return * 1.0 / a.n_total_orders, 4)
         else 0 end                                               as cancel_return_rate
from {{ ref('dim_seller') }} s
left join completed  c on s.seller_id = c.seller_id
left join all_orders a on s.seller_id = a.seller_id
order by gmv_vnd desc
