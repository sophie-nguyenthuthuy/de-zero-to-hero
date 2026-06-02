{#
  Macro: cents_to_vnd
  -------------------
  Dữ liệu raw lưu giá dạng "cents" (đồng * 100) để minh hoạ việc chuẩn hoá.
  Macro này quy đổi về VND thực (đồng) bằng cách chia 100.

  Cách dùng:  {{ cents_to_vnd('unit_price_cents') }}  AS unit_price_vnd
#}
{% macro cents_to_vnd(column_name) %}
    cast(round({{ column_name }} / 100.0, 0) as bigint)
{% endmacro %}


{#
  Macro: vnd_label
  ----------------
  Tạo nhãn hiển thị tiền VND (chuỗi) cho phần exposure/báo cáo, ví dụ
  1500000 -> '1,500,000 ₫'. Dùng để demo macro string trong dbt.
#}
{% macro vnd_label(column_name) %}
    {{ column_name }} || ' ₫'
{% endmacro %}
