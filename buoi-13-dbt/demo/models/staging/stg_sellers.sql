-- Người bán: chuẩn hoá tên (trim + bỏ chữ HOA lộn xộn) và trạng thái.
with source as (
    select * from {{ source('choonline_raw', 'raw_sellers') }}
)

select
    seller_id,
    trim(seller_name)                          as seller_name,
    city,
    cast(joined_at as date)                    as joined_at,
    lower(trim(status))                        as status
from source
