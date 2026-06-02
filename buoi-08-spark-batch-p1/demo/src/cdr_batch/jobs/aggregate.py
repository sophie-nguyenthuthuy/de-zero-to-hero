"""Job AGGREGATE: silver -> các bảng KPI gold.

KPI:
  1. revenue_by_province_day : tổng phút gọi & doanh thu theo tỉnh/ngày
  2. arpu_by_plan            : ARPU (doanh thu / số thuê bao) theo gói cước
  3. top_data_towers        : top tháp sóng theo lưu lượng DATA
  4. call_type_distribution : phân bố call_type

Bài học Buổi 8:
  - groupBy().agg() với nhiều aggregation.
  - CACHE bảng silver vì được dùng lại cho 4 KPI => tránh đọc parquet 4 lần.
  - repartition vs coalesce khi GHI ra gold (xem README).
"""

from __future__ import annotations

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from ..config import Config


def revenue_by_province_day(enriched: DataFrame) -> DataFrame:
    """Tổng phút gọi (VOICE) & doanh thu theo tỉnh/ngày."""
    return (
        enriched.groupBy("province", "ngay")
        .agg(
            F.sum(F.when(F.col("call_type") == "VOICE", F.col("duration_sec")).otherwise(0)).alias(
                "total_voice_sec"
            ),
            F.sum("cost_vnd").alias("revenue_vnd"),
            F.count("*").alias("num_cdr"),
        )
        .withColumn("total_voice_min", F.round(F.col("total_voice_sec") / 60.0, 2))
        .select("province", "ngay", "total_voice_min", "revenue_vnd", "num_cdr")
        .orderBy("ngay", F.col("revenue_vnd").desc())
    )


def arpu_by_plan(enriched: DataFrame) -> DataFrame:
    """ARPU theo gói cước = tổng doanh thu / số thuê bao distinct.

    Chỉ tính thuê bao có trong dim (plan_type không null).
    """
    return (
        enriched.filter(F.col("plan_type").isNotNull())
        .groupBy("plan_type")
        .agg(
            F.sum("cost_vnd").alias("revenue_vnd"),
            F.countDistinct("caller_msisdn").alias("num_subscribers"),
        )
        .withColumn(
            "arpu_vnd",
            F.round(F.col("revenue_vnd") / F.col("num_subscribers"), 0).cast("long"),
        )
        .select("plan_type", "revenue_vnd", "num_subscribers", "arpu_vnd")
        .orderBy(F.col("arpu_vnd").desc())
    )


def top_data_towers(enriched: DataFrame, limit: int = 20) -> DataFrame:
    """Top tháp sóng theo tổng lưu lượng DATA (bytes_used)."""
    return (
        enriched.filter(F.col("call_type") == "DATA")
        .groupBy("cell_tower", "province")
        .agg(
            F.sum("bytes_used").alias("total_bytes"),
            F.count("*").alias("num_sessions"),
        )
        .withColumn("total_gb", F.round(F.col("total_bytes") / F.lit(1024**3), 3))
        .orderBy(F.col("total_bytes").desc())
        .limit(limit)
    )


def call_type_distribution(enriched: DataFrame) -> DataFrame:
    """Phân bố số lượng CDR theo call_type."""
    total = enriched.count()
    return (
        enriched.groupBy("call_type")
        .agg(F.count("*").alias("cnt"))
        .withColumn("pct", F.round(F.col("cnt") / F.lit(total) * 100, 2))
        .orderBy(F.col("cnt").desc())
    )


def run_aggregate(spark: SparkSession, cfg: Config, enriched: DataFrame | None = None) -> dict:
    if enriched is None:
        enriched = spark.read.parquet(str(cfg.silver_parquet))

    # CACHE: silver được tái sử dụng cho 4 KPI bên dưới.
    enriched = enriched.cache()
    enriched.count()  # materialize cache

    tables = {
        "revenue_by_province_day": revenue_by_province_day(enriched),
        "arpu_by_plan": arpu_by_plan(enriched),
        "top_data_towers": top_data_towers(enriched),
        "call_type_distribution": call_type_distribution(enriched),
    }

    cfg.gold_dir.mkdir(parents=True, exist_ok=True)
    for name, tbl in tables.items():
        # coalesce(1): gold table nhỏ => gom về 1 file parquet cho gọn.
        # (Trên data thực, gold lớn thì repartition theo cột phân vùng thay vì coalesce(1).)
        tbl.coalesce(1).write.mode("overwrite").parquet(str(cfg.gold_dir / name))

    enriched.unpersist()
    return tables
