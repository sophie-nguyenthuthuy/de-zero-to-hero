"""NhàTốt Lakehouse — gói medallion (bronze/silver/gold) cho dữ liệu BĐS VN.

Hai chế độ chạy:
  * compose  : Spark + Iceberg + MinIO + Trino (docker-compose.yml)
  * local    : fallback chạy trên ổ đĩa cục bộ bằng PySpark+Iceberg HOẶC DuckDB+Parquet
"""

__version__ = "0.1.0"
