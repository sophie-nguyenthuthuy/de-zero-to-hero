"""Test SALTING: salted_join phải cho KẾT QUẢ Y HỆT naive_join (bất biến).

Đây là invariant quan trọng nhất: tối ưu skew KHÔNG được làm sai kết quả.
"""

from __future__ import annotations

from credit_risk.features.join_pipeline import (
    join_account_to_customer,
    naive_join,
    salted_join,
)


def _sorted_rows(df, cols):
    return sorted([tuple(r[c] for c in cols) for r in df.select(*cols).collect()])


def test_salted_join_equals_naive_with_skew(spark):
    # Vế lớn CÓ SKEW: hot key account_id=1 chiếm phần lớn dòng.
    large_rows = [(1, 10), (1, 20), (1, 30), (1, 40), (2, 5), (3, 7)]
    large = spark.createDataFrame(large_rows, ["account_id", "lifetime_amount"])
    # Vế nhỏ (dim): map account -> customer.
    small = spark.createDataFrame([(1, 1001), (2, 1002), (3, 1003)], ["account_id", "customer_id"])

    naive = naive_join(large, small, key="account_id", how="inner")
    salted = salted_join(large, small, key="account_id", salt_buckets=4, how="inner")

    cols = ["account_id", "lifetime_amount", "customer_id"]
    assert _sorted_rows(salted, cols) == _sorted_rows(naive, cols)
    # cùng số dòng (salting không tạo/mất dòng)
    assert salted.count() == naive.count() == len(large_rows)


def test_salted_join_left_keeps_unmatched(spark):
    # left join: dòng vế lớn không khớp dim vẫn được giữ (customer_id = null).
    large = spark.createDataFrame([(1, 10), (99, 999)], ["account_id", "lifetime_amount"])
    small = spark.createDataFrame([(1, 1001)], ["account_id", "customer_id"])

    naive = naive_join(large, small, key="account_id", how="left")
    salted = salted_join(large, small, key="account_id", salt_buckets=4, how="left")

    cols = ["account_id", "lifetime_amount", "customer_id"]
    assert _sorted_rows(salted, cols) == _sorted_rows(naive, cols)
    assert salted.count() == 2


def test_broadcast_join_correctness(spark):
    # broadcast join cho ra kết quả join đúng (chỉ khác cách thực thi).
    accounts = spark.createDataFrame([(10, 1), (11, 1), (12, 2)], ["account_id", "customer_id"])
    customers = spark.createDataFrame([(1, "Ha Noi"), (2, "Da Nang")], ["customer_id", "province"])
    out = join_account_to_customer(accounts, customers)
    res = {r["account_id"]: r["province"] for r in out.collect()}
    assert res == {10: "Ha Noi", 11: "Ha Noi", 12: "Da Nang"}
