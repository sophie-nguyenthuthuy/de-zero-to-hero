-- Sản phẩm: quy đổi giá cents -> VND (macro), chuẩn hoá category về chữ thường.
with source as (
    select * from {{ source('choonline_raw', 'raw_products') }}
)

select
    product_id,
    seller_id,
    trim(product_name)                       as product_name,
    lower(trim(category))                    as category,
    {{ cents_to_vnd('unit_price_cents') }}   as unit_price_vnd,
    lower(trim(status))                      as status
from source
