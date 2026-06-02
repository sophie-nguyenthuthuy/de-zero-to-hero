"""Job ENRICH: bronze CDR + dim subscribers -> silver.

Bài học Buổi 8:
  - BROADCAST JOIN: dim subscribers nhỏ (vài chục nghìn dòng) => broadcast() để
    Spark gửi bản sao dim tới mọi executor, tránh shuffle bảng CDR khổng lồ.
  - Derive cột peak/offpeak từ giờ gọi (transformation thuần, dễ test).
"""

from __future__ import annotations

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from ..config import Config

# Giờ cao điểm: 8-10h và 18-20h (inclusive). Ngoài ra là off-peak.
PEAK_HOURS = set(range(8, 11)) | set(range(18, 21))


def read_subscribers(spark: SparkSession, cfg: Config) -> DataFrame:
    return (
        spark.read.option("header", True)
        .csv(str(cfg.subscribers_csv))
        .select(
            F.col("msisdn"),
            F.col("plan_type"),
            F.col("plan_name"),
            F.to_date("activated_date").alias("activated_date"),
        )
    )


def add_peak_flag(df: DataFrame) -> DataFrame:
    """Thêm cột `period` = 'peak' / 'offpeak' dựa trên giờ của start_time.

    Transformation thuần — test assert trên DF nhỏ.
    """
    hour = F.hour(F.col("start_time"))
    is_peak = hour.isin(list(PEAK_HOURS))
    return df.withColumn("hour", hour).withColumn(
        "period", F.when(is_peak, F.lit("peak")).otherwise(F.lit("offpeak"))
    )


def join_subscribers(cdr: DataFrame, subs: DataFrame) -> DataFrame:
    """Broadcast join CDR với dim subscribers theo caller_msisdn = msisdn.

    Left join để không mất CDR khi caller không có trong dim (giữ plan_type null).
    """
    return cdr.join(
        F.broadcast(subs),
        cdr["caller_msisdn"] == subs["msisdn"],
        how="left",
    ).drop(subs["msisdn"])


def run_enrich(spark: SparkSession, cfg: Config, bronze: DataFrame | None = None) -> DataFrame:
    if bronze is None:
        bronze = spark.read.parquet(str(cfg.bronze_parquet))
    subs = read_subscribers(spark, cfg)
    enriched = join_subscribers(add_peak_flag(bronze), subs)
    (enriched.write.mode("overwrite").partitionBy("ngay").parquet(str(cfg.silver_parquet)))
    return enriched
