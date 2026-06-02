"""Cấu hình tập trung cho lakehouse (đọc từ biến môi trường, có default an toàn).

Mọi đường dẫn local đều tương đối với gốc project nếu không set tuyệt đối.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

# Gốc project = thư mục demo/ (3 cấp lên từ file này: lakehouse -> src -> demo)
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _abspath(p: str) -> Path:
    path = Path(p)
    return path if path.is_absolute() else (PROJECT_ROOT / path)


@dataclass(frozen=True)
class Config:
    # --- chọn engine cho đường chạy local ---
    # "auto" -> thử spark, không có thì duckdb. Hoặc ép "spark"/"duckdb".
    engine: str = field(default_factory=lambda: os.getenv("LAKEHOUSE_ENGINE", "auto").lower())

    # --- warehouse local ---
    local_warehouse: Path = field(
        default_factory=lambda: _abspath(os.getenv("LOCAL_WAREHOUSE", "_warehouse"))
    )

    # --- thư mục dữ liệu nguồn (raw) do generate_listings.py sinh ra ---
    data_dir: Path = field(default_factory=lambda: _abspath(os.getenv("DATA_DIR", "data")))

    # --- Iceberg catalog (dùng khi chạy Spark) ---
    catalog_name: str = field(default_factory=lambda: os.getenv("CATALOG_NAME", "nhatot"))
    iceberg_warehouse: str = field(
        default_factory=lambda: os.getenv("ICEBERG_WAREHOUSE", "s3://warehouse/iceberg")
    )
    iceberg_rest_uri: str = field(
        default_factory=lambda: os.getenv("ICEBERG_CATALOG_URI", "http://iceberg-rest:8181")
    )

    # --- S3 / MinIO ---
    s3_endpoint: str = field(default_factory=lambda: os.getenv("S3_ENDPOINT", "http://minio:9000"))
    s3_access_key: str = field(default_factory=lambda: os.getenv("AWS_ACCESS_KEY_ID", "minioadmin"))
    s3_secret_key: str = field(
        default_factory=lambda: os.getenv("AWS_SECRET_ACCESS_KEY", "minioadmin123")
    )
    s3_region: str = field(default_factory=lambda: os.getenv("AWS_REGION", "us-east-1"))

    # --- tên schema/namespace medallion ---
    db_bronze: str = "bronze"
    db_silver: str = "silver"
    db_gold: str = "gold"

    # Khi chạy local Spark, dùng catalog hadoop trỏ vào thư mục cục bộ (không cần MinIO).
    use_minio_for_spark: bool = field(
        default_factory=lambda: os.getenv("USE_MINIO_FOR_SPARK", "false").lower() == "true"
    )

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.local_warehouse.mkdir(parents=True, exist_ok=True)


CONFIG = Config()
