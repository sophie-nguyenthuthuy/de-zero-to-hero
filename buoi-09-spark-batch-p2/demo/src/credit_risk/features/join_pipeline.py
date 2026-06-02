"""Join pipeline: ghép customers + accounts + transaction features + loan features + bureau.

Minh hoạ 2 kỹ thuật join nâng cao của Buổi 9:

1) BROADCAST JOIN cho bảng chiều (dimension) NHỎ
   - bureau, loan-agg là bảng nhỏ (1 dòng/khách) -> broadcast() để Spark gửi nguyên
     bảng nhỏ tới mọi executor, tránh shuffle bảng lớn. Nhanh khi 1 vế đủ nhỏ.
   - So với SHUFFLE (sort-merge) join: cả 2 vế bị shuffle theo key -> tốn network.

2) SALTING để xử lý DATA SKEW trên "hot key"
   - Vài account VIP chiếm ~70% transactions -> khi join theo account_id, 1 vài
     partition phình to (skew), 1 task chạy mãi không xong (straggler).
   - Cách xử lý: thêm cột "salt" ngẫu nhiên 0..S-1 vào vế LỚN, và "nhân bản"
     vế NHỎ thành S bản (mỗi bản 1 salt). Join theo (key, salt) -> hot key bị
     tách thành S partition nhỏ, tải được phân đều.
   - LƯU Ý: salting cho join phải KHÔNG đổi kết quả so với naive join — đây là
     bất biến (invariant) được test trong tests/test_join_pipeline.py.

Lưu ý: AQE skewJoin (bật trong spark_session) cũng tự xử skew, nhưng salting
là kỹ thuật "thủ công" cần hiểu rõ -> ta minh hoạ tường minh ở đây.
"""

from __future__ import annotations

from pyspark.sql import DataFrame
from pyspark.sql import functions as F
from pyspark.sql.functions import broadcast


def join_account_to_customer(accounts: DataFrame, customers: DataFrame) -> DataFrame:
    """Ghép account -> customer. customers là dim nhỏ -> BROADCAST.

    broadcast(customers): ép Spark broadcast vế nhỏ thay vì shuffle-join.
    """
    return accounts.join(broadcast(customers), on="customer_id", how="inner")


def salted_join(
    large: DataFrame,
    small: DataFrame,
    key: str,
    salt_buckets: int,
    how: str = "left",
) -> DataFrame:
    """Join large ⋈ small theo `key` nhưng dùng SALTING để chống skew.

    - large: vế lớn, bị skew trên `key` (vd: account_features theo account_id).
    - small: vế nhỏ (vd: dim) — sẽ được nhân bản salt_buckets lần.

    Kết quả TƯƠNG ĐƯƠNG large.join(small, key, how) nhưng tải phân đều hơn.
    """
    # 1) Vế lớn: gán salt ngẫu nhiên 0..S-1 (rải đều hot key ra nhiều bucket).
    large_salted = large.withColumn("_salt", (F.rand(seed=7) * salt_buckets).cast("int"))

    # 2) Vế nhỏ: nhân bản thành S bản, mỗi bản 1 salt từ 0..S-1.
    salt_range = small.sparkSession.range(0, salt_buckets).withColumnRenamed("id", "_salt")
    small_replicated = small.crossJoin(salt_range)

    # 3) Join theo (key, _salt) -> hot key bị tách thành S partition con.
    joined = large_salted.join(small_replicated, on=[key, "_salt"], how=how).drop("_salt")
    return joined


def naive_join(large: DataFrame, small: DataFrame, key: str, how: str = "left") -> DataFrame:
    """Join thông thường (để so sánh tính đúng đắn với salted_join trong test)."""
    return large.join(small, on=key, how=how)


def build_feature_join(
    customers: DataFrame,
    accounts: DataFrame,
    account_features: DataFrame,
    customer_loan_features: DataFrame,
    bureau: DataFrame,
    salt_buckets: int = 8,
) -> DataFrame:
    """Pipeline join hoàn chỉnh -> 1 dòng/customer với đầy đủ feature.

    Các bước:
      a) account_features (LỚN, skew theo account_id) ⋈ accounts (map sang customer)
         -> dùng SALTED join để chống skew theo account_id.
      b) cuộn account-features lên grain customer (sum/avg).
      c) ghép customers + loan_features + bureau (BROADCAST dim nhỏ).
    """
    # (a) accounts là dim nhỏ -> broadcast; account_features là vế lớn/skew.
    #     Ta salt theo account_id để phân đều hot key.
    af_with_cust = salted_join(
        large=account_features,
        small=accounts.select("account_id", "customer_id"),
        key="account_id",
        salt_buckets=salt_buckets,
        how="inner",
    )

    # (b) cuộn lên customer
    cust_txn = af_with_cust.groupBy("customer_id").agg(
        F.sum("lifetime_amount").alias("cust_lifetime_amount"),
        F.sum("lifetime_txn_count").alias("cust_lifetime_txn_count"),
        F.avg("avg_txn_amount").alias("cust_avg_txn_amount"),
        F.sum("total_withdrawal").alias("cust_total_withdrawal"),
        F.sum("total_deposit").alias("cust_total_deposit"),
        F.max("running_total").alias("cust_max_running_total"),
    )

    # (c) ghép các dim nhỏ bằng BROADCAST
    out = (
        customers.join(cust_txn, on="customer_id", how="left")
        .join(broadcast(customer_loan_features), on="customer_id", how="left")
        .join(broadcast(bureau), on="customer_id", how="left")
    )
    return out
