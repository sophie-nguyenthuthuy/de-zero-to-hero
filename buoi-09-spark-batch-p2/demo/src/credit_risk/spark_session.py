"""SparkSession builder cho pipeline credit-risk.

Bật sẵn các tinh chỉnh quan trọng của Buổi 9:
- AQE (Adaptive Query Execution): tự gộp shuffle partition rỗng,
  tự chuyển sort-merge join -> broadcast khi runtime thấy bảng nhỏ,
  và tự xử lý skew join (skewJoin).
- spark.sql.shuffle.partitions: số partition sau shuffle. Mặc định Spark = 200,
  quá lớn khi data nhỏ/local -> hạ xuống để tránh hàng trăm task rỗng.
- autoBroadcastJoinThreshold: ngưỡng để Spark tự broadcast bảng nhỏ.
"""

from __future__ import annotations

from pyspark.sql import SparkSession

from .config import Config


def build_spark(cfg: Config, app_name: str = "credit-risk-pipeline") -> SparkSession:
    builder = (
        SparkSession.builder.appName(app_name)
        .master(cfg.spark_master)
        # --- Shuffle: số partition sau khi shuffle ---
        .config("spark.sql.shuffle.partitions", str(cfg.shuffle_partitions))
        # --- AQE: "bộ não" tự tối ưu lúc runtime ---
        .config("spark.sql.adaptive.enabled", str(cfg.aqe_enabled).lower())
        .config("spark.sql.adaptive.coalescePartitions.enabled", "true")
        # AQE skew-join: tự phát hiện partition lệch và tách nhỏ
        .config("spark.sql.adaptive.skewJoin.enabled", "true")
        # --- Tự broadcast bảng < 10MB (mặc định). Đặt -1 để tắt auto-broadcast ---
        .config("spark.sql.autoBroadcastJoinThreshold", str(10 * 1024 * 1024))
        # --- Tắt log thừa, dùng warehouse cục bộ ---
        .config("spark.sql.warehouse.dir", f"{cfg.data_dir}/spark-warehouse")
        .config("spark.ui.showConsoleProgress", "false")
    )
    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    return spark
