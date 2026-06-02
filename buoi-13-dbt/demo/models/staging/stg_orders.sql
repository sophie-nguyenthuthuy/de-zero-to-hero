-- Đơn hàng: chuẩn hoá ngày & trạng thái, thêm cờ tiện lợi cho tầng sau.
with source as (
    select * from {{ source('choonline_raw', 'raw_orders') }}
)

select
    order_id,
    buyer_id,
    cast(order_date as date)                          as order_date,
    date_trunc('month', cast(order_date as date))     as order_month,
    lower(trim(order_status))                         as order_status,
    channel,
    case when lower(trim(order_status)) = 'completed'
         then true else false end                     as is_completed,
    case when lower(trim(order_status)) in ('cancelled', 'returned')
         then true else false end                     as is_cancelled_or_returned
from source
