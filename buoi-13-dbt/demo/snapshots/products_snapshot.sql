{#
  SNAPSHOT (SCD Type 2) cho sản phẩm.
  -----------------------------------
  Theo dõi thay đổi GIÁ và TRẠNG THÁI của sản phẩm theo thời gian. dbt tự tạo
  các cột dbt_valid_from / dbt_valid_to để biết một bản ghi có hiệu lực khi nào.
  strategy=check: so sánh các cột trong check_cols để phát hiện thay đổi.
#}
{% snapshot products_snapshot %}

{{
    config(
        target_schema='snapshots',
        unique_key='product_id',
        strategy='check',
        check_cols=['unit_price_vnd', 'status']
    )
}}

select
    product_id,
    seller_id,
    product_name,
    category,
    unit_price_vnd,
    status
from {{ ref('stg_products') }}

{% endsnapshot %}
