"""Cấu hình tập trung cho pipeline DuLịchViệt.

Mọi đường dẫn đều suy ra từ ROOT của repo demo, nên pipeline chạy được
bất kể cwd. Có thể override qua biến môi trường DLV_DATA_DIR.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# demo/src/dulichviet/config.py -> demo/
ROOT = Path(__file__).resolve().parents[2]


def _data_root() -> Path:
    override = os.environ.get("DLV_DATA_DIR")
    return Path(override).resolve() if override else (ROOT / "data")


@dataclass(frozen=True)
class Settings:
    """Tập hợp đường dẫn + tham số vận hành.

    `data` và `run_date` được đọc *động* từ biến môi trường mỗi lần truy cập,
    nên test có thể trỏ DLV_DATA_DIR sang thư mục tạm mà không cần dựng lại
    đối tượng Settings ở mọi module.
    """

    root: Path = ROOT

    # Seed cố định để dữ liệu sinh ra có thể tái lập (tests dựa vào điều này).
    seed: int = 42

    @property
    def data(self) -> Path:
        return _data_root()

    @property
    def run_date(self) -> str:
        # Mốc thời gian logic của lần chạy (dùng cho freshness + partition).
        return os.environ.get("DLV_RUN_DATE", "2026-06-01")

    @property
    def raw_dir(self) -> Path:
        """Nơi chứa các file nguồn thô (CSV/JSON/JSONL)."""
        return self.data / "raw"

    @property
    def bronze_dir(self) -> Path:
        return self.data / "bronze"

    @property
    def silver_dir(self) -> Path:
        return self.data / "silver"

    @property
    def gold_dir(self) -> Path:
        return self.data / "gold"

    @property
    def quarantine_dir(self) -> Path:
        """Bản ghi bẩn bị tách ra khỏi luồng chính."""
        return self.data / "quarantine"

    @property
    def reports_dir(self) -> Path:
        return self.data / "reports"

    @property
    def warehouse_path(self) -> Path:
        """File DuckDB của kho dữ liệu."""
        return self.data / "warehouse.duckdb"

    @property
    def sql_dir(self) -> Path:
        return self.root / "sql"

    def ensure_dirs(self) -> None:
        for d in (
            self.raw_dir,
            self.bronze_dir,
            self.silver_dir,
            self.gold_dir,
            self.quarantine_dir,
            self.reports_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)


SETTINGS = Settings()

# Danh sách điểm đến chuẩn hoá (canonical) + alias hay gặp trong dữ liệu bẩn.
DESTINATION_CANONICAL: dict[str, str] = {
    "ha long": "Hạ Long",
    "halong": "Hạ Long",
    "hạ long": "Hạ Long",
    "vịnh hạ long": "Hạ Long",
    "hoi an": "Hội An",
    "hội an": "Hội An",
    "hoian": "Hội An",
    "da lat": "Đà Lạt",
    "đà lạt": "Đà Lạt",
    "dalat": "Đà Lạt",
    "phu quoc": "Phú Quốc",
    "phú quốc": "Phú Quốc",
    "phuquoc": "Phú Quốc",
    "sa pa": "Sa Pa",
    "sapa": "Sa Pa",
    "sa-pa": "Sa Pa",
    "nha trang": "Nha Trang",
    "nhatrang": "Nha Trang",
}


def canon_destination(raw: str | None) -> str | None:
    """Chuẩn hoá tên điểm đến về dạng canonical, trả None nếu không nhận diện."""
    if raw is None:
        return None
    key = " ".join(str(raw).strip().lower().split())
    return DESTINATION_CANONICAL.get(key)
