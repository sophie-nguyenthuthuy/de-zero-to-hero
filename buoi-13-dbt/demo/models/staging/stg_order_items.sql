-- Dòng hàng: quy đổi giá VND và tính thành tiền theo dòng.
with source as (
    select * from {{ source('choonline_raw', 'raw_order_items') }}
)

select
    order_item_id,
    order_id,
    product_id,
    quantity,
    {{ cents_to_vnd('unit_price_cents') }}                        as unit_price_vnd,
    {{ cents_to_vnd('unit_price_cents') }} * quantity             as line_amount_vnd
from source
