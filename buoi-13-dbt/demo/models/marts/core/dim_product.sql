-- Chiều sản phẩm, gắn nhãn ngành hàng tiếng Việt từ seed category_mapping.
with products as (
    select * from {{ ref('stg_products') }}
),

mapping as (
    select * from {{ ref('category_mapping') }}
)

select
    p.product_id,
    p.seller_id,
    p.product_name,
    p.category,
    coalesce(m.category_vn, p.category)   as category_vn,
    coalesce(m.industry_group, 'Khác')    as industry_group,
    p.unit_price_vnd,
    p.status
from products p
left join mapping m on p.category = m.category
