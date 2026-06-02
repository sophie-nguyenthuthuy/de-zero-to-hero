-- Bảng fact cấp ĐƠN HÀNG. Hạt: 1 dòng = 1 order.
select
    order_id,
    buyer_id,
    order_date,
    order_month,
    order_status,
    channel,
    is_completed,
    is_cancelled_or_returned,
    n_items,
    total_quantity,
    order_amount_vnd,
    payment_method,
    payment_status,
    carrier,
    shipment_status
from {{ ref('int_order_enriched') }}
