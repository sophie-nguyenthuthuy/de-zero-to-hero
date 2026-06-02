-- Chiều người bán.
select
    seller_id,
    seller_name,
    city,
    joined_at,
    status
from {{ ref('stg_sellers') }}
