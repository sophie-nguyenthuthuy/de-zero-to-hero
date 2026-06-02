-- int_seller_daily
-- -----------------
-- Doanh thu theo NGÀY của từng người bán (chỉ tính đơn completed).
-- Quy người bán về theo product của từng dòng hàng.
with items as (
    select
        oi.order_item_id,
        oi.order_id,
        oi.line_amount_vnd,
        p.seller_id,
        p.category
    from {{ ref('stg_order_items') }} oi
    inner join {{ ref('stg_products') }} p
        on oi.product_id = p.product_id
),

orders as (
    select order_id, order_date, is_completed
    from {{ ref('stg_orders') }}
)

select
    i.seller_id,
    o.order_date,
    i.category,
    count(distinct i.order_id)    as n_orders,
    sum(i.line_amount_vnd)        as gmv_vnd
from items i
inner join orders o on i.order_id = o.order_id
where o.is_completed
group by 1, 2, 3
