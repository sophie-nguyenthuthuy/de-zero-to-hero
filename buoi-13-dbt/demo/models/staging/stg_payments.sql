-- Thanh toán: chuẩn hoá phương thức (NULL -> 'unknown') và trạng thái.
with source as (
    select * from {{ source('choonline_raw', 'raw_payments') }}
)

select
    payment_id,
    order_id,
    coalesce(nullif(trim(payment_method), ''), 'unknown')   as payment_method,
    lower(trim(payment_status))                             as payment_status,
    cast(paid_at as timestamp)                              as paid_at
from source
