-- Singular test: GMV theo tháng không bao giờ âm.
-- dbt PASS khi truy vấn này trả về 0 dòng.
select
    order_month,
    category_vn,
    gmv_vnd
from {{ ref('mart_gmv_monthly') }}
where gmv_vnd < 0
