"""Job INGEST: raw CSV -> bronze parquet (đã ép kiểu), partition theo ngay.

Bài học Buổi 8:
  - Đọc CSV với schema TƯỜNG MINH (không inferSchema trên data lớn vì tốn 1 pass quét).
  - Ghi parquet partitionBy("ngay") => Spark tạo cây thư mục ngay=YYYY-MM-DD,
    giúp partition pruning khi đọc lại (chỉ quét partition cần thiết).
"""

from __future__ import annotations

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import (
    IntegerType,
    LongType,
    StringType,
    StructField,
    StructType,
    TimestampType,
)

from ..config import Config

# Schema tường minh cho file raw CSV (cột ngay đến từ tên thư mục partition).
RAW_SCHEMA = StructType(
    [
        StructField("cdr_id", StringType(), False),
        StructField("caller_msisdn", StringType(), False),
        StructField("callee_msisdn", StringType(), True),
        StructField("start_time", TimestampType(), True),
        StructField("duration_sec", IntegerType(), True),
        StructField("call_type", StringType(), True),
        StructField("cell_tower", StringType(), True),
        StructField("province", StringType(), True),
        StructField("bytes_used", LongType(), True),
        StructField("cost_vnd", LongType(), True),
    ]
)


def read_raw(spark: SparkSession, cfg: Config) -> DataFrame:
    """Đọc toàn bộ raw CSV partition theo ngay.

    basePath + recursiveFileLookup giúp Spark hiểu cột partition `ngay` từ
    đường dẫn ngay=YYYY-MM-DD.
    """
    return (
        spark.read.option("header", True)
        .option("basePath", str(cfg.raw_csv_dir))
        .schema(RAW_SCHEMA)
        .csv(f"{cfg.raw_csv_dir}/ngay=*/*.csv")
        # Lấy lại cột partition `ngay` từ đường dẫn file.
        .withColumn("ngay", F.to_date(F.col("start_time")))
    )


def clean(df: DataFrame) -> DataFrame:
    """Transformation thuần (df -> df): loại bản ghi bẩn, chuẩn hoá.

    Tách riêng để test trên DataFrame nhỏ.
    """
    return (
        df.filter(F.col("cdr_id").isNotNull())
        .filter(F.col("duration_sec") >= 0)
        .filter(F.col("call_type").isin("VOICE", "SMS", "DATA"))
        .withColumn("call_type", F.upper(F.trim(F.col("call_type"))))
        .withColumn("bytes_used", F.coalesce(F.col("bytes_used"), F.lit(0)))
        .withColumn("cost_vnd", F.coalesce(F.col("cost_vnd"), F.lit(0)))
        .dropDuplicates(["cdr_id"])
    )


def run_ingest(spark: SparkSession, cfg: Config) -> DataFrame:
    raw = read_raw(spark, cfg)
    bronze = clean(raw)
    (bronze.write.mode("overwrite").partitionBy("ngay").parquet(str(cfg.bronze_parquet)))
    return bronze
