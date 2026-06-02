"""Builder cho SparkSession local[*].

Tách riêng để cả job production lẫn test đều dùng chung một cách tạo session.
Các tunable (shuffle partitions, driver memory) gom về một chỗ.
"""

from __future__ import annotations

from pyspark.sql import SparkSession

from .config import Config


def build_spark(app_name: str = "viettelx-cdr-batch", cfg: Config | None = None) -> SparkSession:
    """Tạo SparkSession chạy local (không cần cụm).

    pyspark từ pip đã đóng gói sẵn Spark, chỉ cần JRE trên máy.
    """
    cfg = cfg or Config()
    builder = (
        SparkSession.builder.appName(app_name)
        .master(cfg.master)
        .config("spark.driver.memory", cfg.driver_memory)
        # shuffle.partitions mặc định của Spark là 200 — quá lớn cho data nhỏ
        # khi chạy local => set nhỏ lại để tránh sinh hàng trăm file rỗng.
        .config("spark.sql.shuffle.partitions", str(cfg.shuffle_partitions))
        # Ghi đè partition cụ thể thay vì xoá cả thư mục (an toàn khi re-run).
        .config("spark.sql.sources.partitionOverwriteMode", "dynamic")
        # Tắt Spark UI khi chạy test cho gọn? -> giữ bật để học viên xem được.
        .config("spark.ui.showConsoleProgress", "false")
    )
    spark = builder.getOrCreate()
    # Giảm log để output Makefile dễ đọc; học viên muốn xem chi tiết đổi WARN->INFO.
    spark.sparkContext.setLogLevel("WARN")
    return spark
