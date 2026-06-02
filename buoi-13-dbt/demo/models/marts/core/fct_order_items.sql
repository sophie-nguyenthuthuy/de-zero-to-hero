-- Bảng fact cấp DÒNG HÀNG. Hạt: 1 dòng = 1 SKU trong 1 đơn.
-- Gắn seller_id & category (từ product) để phân tích theo người bán/ngành hàng.
with items as (
    select * from {{ ref('stg_order_items') }}
),

products as (
    select product_id, seller_id, category from {{ ref('stg_products') }}
),

orders as (
    select order_id, order_date, order_month, order_status, is_completed
    from {{ ref('stg_orders') }}
)

select
    i.order_item_id,
    i.order_id,
    i.product_id,
    p.seller_id,
    p.category,
    o.order_date,
    o.order_month,
    o.order_status,
    o.is_completed,
    i.quantity,
    i.unit_price_vnd,
    i.line_amount_vnd
from items i
inner join products p on i.product_id = p.product_id
inner join orders   o on i.order_id = o.order_id
