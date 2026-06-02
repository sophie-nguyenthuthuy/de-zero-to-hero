{#
  Custom generic test: test_positive
  ----------------------------------
  Kiểm tra một cột luôn > 0 (ví dụ số lượng, giá tiền). Trả về các dòng
  vi phạm; dbt coi test PASS khi không có dòng nào trả về.

  Dùng trong schema.yml:
    columns:
      - name: quantity
        tests:
          - positive
#}
{% test positive(model, column_name) %}

select
    {{ column_name }}
from {{ model }}
where {{ column_name }} is not null
  and {{ column_name }} <= 0

{% endtest %}
