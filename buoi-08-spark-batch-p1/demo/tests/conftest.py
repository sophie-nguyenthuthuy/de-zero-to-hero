"""Fixtures dùng chung cho test.

SparkSession local scope=session để khởi tạo 1 lần (Spark startup khá chậm).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Đảm bảo import được package từ src/ khi chạy pytest.
SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

SAMPLE_DIR = Path(__file__).resolve().parents[1] / "sample"


@pytest.fixture(scope="session")
def spark():
    from pyspark.sql import SparkSession

    spark = (
        SparkSession.builder.appName("cdr-batch-tests")
        .master("local[2]")
        .config("spark.sql.shuffle.partitions", "2")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    yield spark
    spark.stop()


@pytest.fixture()
def cdr_df(spark):
    from cdr_batch.jobs.ingest import RAW_SCHEMA

    df = spark.read.option("header", True).schema(RAW_SCHEMA).csv(str(SAMPLE_DIR / "cdr_tiny.csv"))
    from pyspark.sql import functions as F

    return df.withColumn("ngay", F.to_date(F.col("start_time")))


@pytest.fixture()
def subs_df(spark):
    from pyspark.sql import functions as F

    return (
        spark.read.option("header", True)
        .csv(str(SAMPLE_DIR / "subscribers_tiny.csv"))
        .select(
            F.col("msisdn"),
            F.col("plan_type"),
            F.col("plan_name"),
            F.to_date("activated_date").alias("activated_date"),
        )
    )
