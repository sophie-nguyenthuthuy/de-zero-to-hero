"""Feature từ bảng loans (grain customer).

- repayment_ratio  : amount_paid / principal (đã trả bao nhiêu %).
- utilization      : dư nợ còn lại / principal (= 1 - repayment_ratio).
- dpd_bucket       : phân nhóm số ngày quá hạn (days-past-due buckets).
- has_default      : cờ từng default.

Transform thuần df->df.
"""

from __future__ import annotations

from pyspark.sql import DataFrame
from pyspark.sql import functions as F


def dpd_bucket_col(dpd_col: str = "days_past_due"):
    """Phân nhóm DPD chuẩn ngành: 0 / 1-29 / 30-59 / 60-89 / 90+."""
    c = F.col(dpd_col)
    return (
        F.when(c <= 0, F.lit("0"))
        .when(c < 30, F.lit("1-29"))
        .when(c < 60, F.lit("30-59"))
        .when(c < 90, F.lit("60-89"))
        .otherwise(F.lit("90+"))
    )


def add_loan_features(loans: DataFrame) -> DataFrame:
    """Thêm feature mức khoản vay (giữ grain loan_id)."""
    return (
        loans.withColumn(
            "repayment_ratio",
            F.when(F.col("principal") > 0, F.col("amount_paid") / F.col("principal")).otherwise(
                F.lit(0.0)
            ),
        )
        .withColumn("utilization", F.lit(1.0) - F.col("repayment_ratio"))
        .withColumn("dpd_bucket", dpd_bucket_col("days_past_due"))
        .withColumn("has_default", (F.col("status") == "default").cast("int"))
    )


def aggregate_customer_loans(loans: DataFrame) -> DataFrame:
    """Gộp về grain CUSTOMER (1 khách có thể nhiều khoản vay)."""
    feat = add_loan_features(loans)
    return feat.groupBy("customer_id").agg(
        F.sum("principal").alias("total_principal"),
        F.sum("amount_paid").alias("total_paid"),
        F.avg("repayment_ratio").alias("avg_repayment_ratio"),
        F.avg("utilization").alias("avg_utilization"),
        F.max("days_past_due").alias("max_days_past_due"),
        F.max("has_default").alias("ever_default"),
        F.count("*").alias("num_loans"),
    )
