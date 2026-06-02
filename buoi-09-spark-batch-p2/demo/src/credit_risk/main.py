"""Orchestrate pipeline credit-risk: đọc parquet -> feature -> join -> risk -> ghi gold.

Minh hoạ thêm:
- cache() bảng dùng lại nhiều lần (feature account) để tránh tính lại.
- .explain() dump physical plan của BIG JOIN (xem broadcast/skew trong plan).
- ghi gold dùng BUCKETING (bucketBy) theo customer_id -> lần sau join theo
  customer_id không cần shuffle lại (pre-shuffled on disk).

Chạy:  python -m credit_risk.main         (cần data đã sinh trước bằng generate)
       python -m credit_risk.main --explain-only
"""

from __future__ import annotations

import sys

from loguru import logger
from pyspark.sql import SparkSession

from .config import Config
from .features.join_pipeline import build_feature_join
from .features.loan_features import aggregate_customer_loans
from .features.risk_score import add_risk_score
from .features.transaction_features import aggregate_account_features
from .features.udfs import add_income_risk
from .spark_session import build_spark


def read_inputs(spark: SparkSession, cfg: Config):
    customers = spark.read.parquet(cfg.customers_path)
    accounts = spark.read.parquet(cfg.accounts_path)
    transactions = spark.read.parquet(cfg.transactions_path)
    loans = spark.read.parquet(cfg.loans_path)
    bureau = spark.read.parquet(cfg.bureau_path)
    return customers, accounts, transactions, loans, bureau


def build_gold(spark: SparkSession, cfg: Config, explain_only: bool = False):
    customers, accounts, transactions, loans, bureau = read_inputs(spark, cfg)

    # 1) Feature account-level từ transactions (window functions).
    #    cache() vì dùng lại trong join + có thể explain nhiều lần.
    account_features = aggregate_account_features(
        transactions, cfg.rolling_short_days, cfg.rolling_long_days
    ).cache()
    logger.info("account_features: {} dòng (đã cache)", account_features.count())

    # 2) Feature loan-level -> customer-level.
    customer_loans = aggregate_customer_loans(loans)

    # 3) BIG JOIN: ghép tất cả -> 1 dòng/customer (broadcast dim + salting skew).
    feature_join = build_feature_join(
        customers=customers,
        accounts=accounts,
        account_features=account_features,
        customer_loan_features=customer_loans,
        bureau=bureau,
        salt_buckets=cfg.salt_buckets,
    )

    # ---- DUMP physical plan của big join (đọc broadcast/skew/exchange) ----
    logger.info("===== PHYSICAL PLAN (big join) =====")
    plan = feature_join._jdf.queryExecution().executedPlan().toString()
    print(plan)
    if explain_only:
        return None

    # 4) income_risk bằng pandas_udf (vectorized) + risk score rule-based.
    scored = add_income_risk(feature_join, "monthly_income", use_pandas=True)
    scored = add_risk_score(scored)

    gold_features = feature_join
    gold_risk = scored.select(
        "customer_id",
        "customer_code",
        "province",
        "occupation",
        "monthly_income",
        "bureau_score",
        "max_days_past_due",
        "avg_utilization",
        "ever_default",
        "income_risk",
        "risk_score",
        "risk_band",
    )

    # 5) Ghi gold. risk_scores dùng BUCKETING theo customer_id (cần saveAsTable).
    (gold_features.write.mode("overwrite").parquet(cfg.gold_features_path))
    # drop trước để rerun idempotent (bucketed table cần saveAsTable, không ghi parquet trực tiếp)
    spark.sql("DROP TABLE IF EXISTS gold_risk_scores")
    (
        gold_risk.write.mode("overwrite")
        .format("parquet")
        .bucketBy(8, "customer_id")  # pre-shuffle on disk theo customer_id
        .sortBy("customer_id")
        .option("path", cfg.gold_risk_path)
        .saveAsTable("gold_risk_scores")
    )

    logger.info("Đã ghi gold features -> {}", cfg.gold_features_path)
    logger.info("Đã ghi gold risk_scores (bucketed) -> {}", cfg.gold_risk_path)

    # In thử vài dòng risk + phân bố band
    logger.info("===== MẪU RISK SCORES =====")
    gold_risk.orderBy("customer_id").show(10, truncate=False)
    logger.info("===== PHÂN BỐ RISK BAND =====")
    gold_risk.groupBy("risk_band").count().orderBy("risk_band").show()

    account_features.unpersist()
    return gold_risk


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    explain_only = "--explain-only" in argv
    cfg = Config.from_env()
    spark = build_spark(cfg, app_name="credit-risk-main")
    try:
        build_gold(spark, cfg, explain_only=explain_only)
    finally:
        spark.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
