-- GMV theo THÁNG và ngành hàng (chỉ tính đơn completed).
with items as (
    select * from {{ ref('fct_order_items') }}
),

product_category as (
    select category, category_vn, industry_group
    from {{ ref('dim_product') }}
    group by 1, 2, 3
)

select
    i.order_month,
    pc.category_vn,
    pc.industry_group,
    count(distinct i.order_id)       as n_orders,
    sum(i.quantity)                  as total_quantity,
    sum(i.line_amount_vnd)           as gmv_vnd
from items i
left join product_category pc on i.category = pc.category
where i.is_completed
group by 1, 2, 3
order by 1, 6 desc
