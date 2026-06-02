-- Người mua: chuẩn hoá kiểu ngày đăng ký.
with source as (
    select * from {{ source('choonline_raw', 'raw_buyers') }}
)

select
    buyer_id,
    trim(buyer_name)            as buyer_name,
    city,
    cast(signup_at as date)     as signup_at
from source
