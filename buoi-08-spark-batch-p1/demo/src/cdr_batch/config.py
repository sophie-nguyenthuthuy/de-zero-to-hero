"""Cấu hình tập trung cho pipeline CDR.

Đọc từ biến môi trường (có thể nạp từ .env qua Makefile) với default hợp lý
để `make all` chạy được ngay trên máy local chỉ với PySpark + JRE.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# Thư mục gốc của project (…/demo)
ROOT = Path(__file__).resolve().parents[2]


def _int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    return int(raw) if raw not in (None, "") else default


def _str(name: str, default: str) -> str:
    raw = os.environ.get(name)
    return raw if raw not in (None, "") else default


@dataclass(frozen=True)
class Config:
    # Sinh dữ liệu
    num_rows: int = _int("CDR_NUM_ROWS", 500_000)
    num_subs: int = _int("CDR_NUM_SUBS", 20_000)
    num_days: int = _int("CDR_NUM_DAYS", 3)
    seed: int = _int("CDR_SEED", 42)

    # Đường dẫn
    data_dir: Path = ROOT / _str("CDR_DATA_DIR", "data")
    output_dir: Path = ROOT / _str("CDR_OUTPUT_DIR", "output")

    # Spark
    master: str = _str("SPARK_MASTER", "local[*]")
    driver_memory: str = _str("SPARK_DRIVER_MEMORY", "2g")
    shuffle_partitions: int = _int("SPARK_SHUFFLE_PARTITIONS", 8)

    # --- Layout layer (medallion-ish) ---
    @property
    def raw_csv_dir(self) -> Path:
        """raw CSV partition theo ngay/ — đầu vào của ingest."""
        return self.data_dir / "raw_cdr_csv"

    @property
    def subscribers_csv(self) -> Path:
        return self.data_dir / "subscribers.csv"

    @property
    def bronze_parquet(self) -> Path:
        """CDR đã ép kiểu, partition theo ngay — output của ingest."""
        return self.output_dir / "bronze_cdr"

    @property
    def silver_parquet(self) -> Path:
        """CDR đã enrich (join dim, peak/offpeak) — output của enrich."""
        return self.output_dir / "silver_cdr_enriched"

    @property
    def gold_dir(self) -> Path:
        """Các bảng KPI gold."""
        return self.output_dir / "gold"

    @property
    def summary_csv_dir(self) -> Path:
        return self.output_dir / "summary_csv"


# Các tỉnh/thành phổ biến để gắn cho cell tower
PROVINCES = [
    "Ha Noi",
    "Ho Chi Minh",
    "Da Nang",
    "Hai Phong",
    "Can Tho",
    "Nghe An",
    "Thanh Hoa",
    "Binh Duong",
    "Dong Nai",
    "Khanh Hoa",
]

CALL_TYPES = ["VOICE", "SMS", "DATA"]
PLAN_TYPES = ["prepaid", "postpaid"]
