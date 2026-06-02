-- int_order_enriched
-- -------------------
-- Gộp đơn hàng với: tổng tiền từ order_items, người mua, trạng thái thanh toán,
-- trạng thái vận chuyển. Đây là "khối xây dựng" cho fct_orders và các mart.
with orders as (
    select * from {{ ref('stg_orders') }}
),

items_agg as (
    select
        order_id,
        count(*)                  as n_items,
        sum(quantity)             as total_quantity,
        sum(line_amount_vnd)      as order_amount_vnd
    from {{ ref('stg_order_items') }}
    group by 1
),

payments as (
    select
        order_id,
        payment_method,
        payment_status
    from {{ ref('stg_payments') }}
),

shipments as (
    select
        order_id,
        carrier,
        shipment_status
    from {{ ref('stg_shipments') }}
),

buyers as (
    select buyer_id, buyer_name, city as buyer_city
    from {{ ref('stg_buyers') }}
)

select
    o.order_id,
    o.buyer_id,
    b.buyer_name,
    b.buyer_city,
    o.order_date,
    o.order_month,
    o.order_status,
    o.channel,
    o.is_completed,
    o.is_cancelled_or_returned,
    coalesce(i.n_items, 0)               as n_items,
    coalesce(i.total_quantity, 0)        as total_quantity,
    coalesce(i.order_amount_vnd, 0)      as order_amount_vnd,
    p.payment_method,
    p.payment_status,
    s.carrier,
    s.shipment_status
from orders o
left join items_agg i on o.order_id = i.order_id
left join payments  p on o.order_id = p.order_id
left join shipments s on o.order_id = s.order_id
left join buyers    b on o.buyer_id = b.buyer_id
