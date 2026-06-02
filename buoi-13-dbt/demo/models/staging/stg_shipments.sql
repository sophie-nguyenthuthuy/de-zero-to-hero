-- Vận chuyển: chuẩn hoá trạng thái & ngày giao.
with source as (
    select * from {{ source('choonline_raw', 'raw_shipments') }}
)

select
    shipment_id,
    order_id,
    carrier,
    lower(trim(shipment_status))      as shipment_status,
    cast(shipped_at as timestamp)     as shipped_at
from source
