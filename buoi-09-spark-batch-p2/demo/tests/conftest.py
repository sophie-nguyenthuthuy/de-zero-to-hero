"""Fixtures pytest: SparkSession cục bộ dùng chung cho toàn bộ test."""

from __future__ import annotations

import pytest
from pyspark.sql import SparkSession


@pytest.fixture(scope="session")
def spark():
    spark = (
        SparkSession.builder.appName("credit-risk-tests")
        .master("local[2]")
        # data test rất nhỏ -> 1 shuffle partition là đủ, chạy nhanh
        .config("spark.sql.shuffle.partitions", "1")
        .config("spark.sql.adaptive.enabled", "true")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.warehouse.dir", "/tmp/credit-risk-test-warehouse")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    yield spark
    spark.stop()
