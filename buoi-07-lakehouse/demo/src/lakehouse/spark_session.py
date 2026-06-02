"""Builder cho SparkSession đã wiring sẵn Apache Iceberg + S3A (MinIO) HOẶC warehouse local.

Có 2 chế độ:
  * MinIO/REST catalog (chạy trong container Spark của compose):
        catalog `nhatot` kiểu `rest` -> Iceberg REST -> warehouse s3://...
  * Local hadoop catalog (fallback không Docker):
        catalog `nhatot` kiểu `hadoop` -> thư mục cục bộ LOCAL_WAREHOUSE/iceberg

Lưu ý: import pyspark được đặt TRONG hàm để gói vẫn import được khi máy không có Spark
(đường DuckDB không cần pyspark).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from loguru import logger

from lakehouse.config import CONFIG

if TYPE_CHECKING:  # pragma: no cover
    from pyspark.sql import SparkSession

ICEBERG_VERSION = "1.5.2"
SCALA_VERSION = "2.12"
SPARK_MAJOR = "3.5"


def _packages() -> str:
    return ",".join(
        [
            f"org.apache.iceberg:iceberg-spark-runtime-{SPARK_MAJOR}_{SCALA_VERSION}:{ICEBERG_VERSION}",
            "org.apache.hadoop:hadoop-aws:3.3.4",
            "software.amazon.awssdk:bundle:2.20.18",
            "software.amazon.awssdk:url-connection-client:2.20.18",
        ]
    )


def build_spark(app_name: str = "nhatot-lakehouse") -> SparkSession:
    """Tạo SparkSession. Raise ImportError nếu pyspark không có (caller sẽ fallback)."""
    from pyspark.sql import SparkSession  # noqa: PLC0415

    cat = CONFIG.catalog_name
    builder = (
        SparkSession.builder.appName(app_name)
        .config("spark.jars.packages", _packages())
        .config(
            "spark.sql.extensions",
            "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions",
        )
        .config(f"spark.sql.catalog.{cat}", "org.apache.iceberg.spark.SparkCatalog")
    )

    if CONFIG.use_minio_for_spark:
        logger.info("Spark wiring: Iceberg REST catalog + MinIO (S3A)")
        builder = (
            builder.config(f"spark.sql.catalog.{cat}.type", "rest")
            .config(f"spark.sql.catalog.{cat}.uri", CONFIG.iceberg_rest_uri)
            .config(f"spark.sql.catalog.{cat}.warehouse", CONFIG.iceberg_warehouse)
            .config(f"spark.sql.catalog.{cat}.io-impl", "org.apache.iceberg.aws.s3.S3FileIO")
            .config(f"spark.sql.catalog.{cat}.s3.endpoint", CONFIG.s3_endpoint)
            .config(f"spark.sql.catalog.{cat}.s3.path-style-access", "true")
            .config("spark.hadoop.fs.s3a.endpoint", CONFIG.s3_endpoint)
            .config("spark.hadoop.fs.s3a.access.key", CONFIG.s3_access_key)
            .config("spark.hadoop.fs.s3a.secret.key", CONFIG.s3_secret_key)
            .config("spark.hadoop.fs.s3a.path.style.access", "true")
            .config("spark.hadoop.fs.s3a.impl", "org.apache.hadoop.fs.s3a.S3AFileSystem")
        )
    else:
        wh = str(CONFIG.local_warehouse / "iceberg")
        logger.info("Spark wiring: Iceberg hadoop catalog local -> {}", wh)
        builder = builder.config(f"spark.sql.catalog.{cat}.type", "hadoop").config(
            f"spark.sql.catalog.{cat}.warehouse", wh
        )

    builder = builder.config("spark.sql.defaultCatalog", cat)
    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    return spark


def spark_available() -> bool:
    try:
        import pyspark  # noqa: F401, PLC0415

        return True
    except Exception:  # pragma: no cover
        return False
