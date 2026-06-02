{#
  Override mặc định của dbt: thay vì ghép <target_schema>_<custom_schema>
  (vd "main_raw"), dùng thẳng tên custom schema ("raw", "staging", "core"...).
  Nhờ vậy nguồn (sources) khai báo schema: raw khớp đúng nơi seeds nạp vào,
  và toàn bộ schema gom gọn trong 1 file choonline.duckdb đúng như thiết kế.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
