-- Singular test: mọi order_id ở fct_order_items phải tồn tại trong fct_orders,
-- và ngược lại mọi đơn có dòng hàng phải khớp. Phát hiện lệch hạt dữ liệu.
with items_orders as (
    select distinct order_id from {{ ref('fct_order_items') }}
),

fact_orders as (
    select order_id from {{ ref('fct_orders') }}
),

-- order_item tham chiếu tới đơn không tồn tại (mồ côi)
orphan_items as (
    select i.order_id
    from items_orders i
    left join fact_orders o on i.order_id = o.order_id
    where o.order_id is null
)

select * from orphan_items
