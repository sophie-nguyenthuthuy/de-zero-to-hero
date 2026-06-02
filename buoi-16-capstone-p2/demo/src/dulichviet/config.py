"""Cấu hình tập trung: đường dẫn, hằng số nghiệp vụ, danh mục điểm đến.

Tất cả đường dẫn đều suy ra từ ROOT để chạy được ở mọi máy mà không cần biến môi trường.
"""

from __future__ import annotations

import os
from pathlib import Path

# ROOT = thư mục demo/ (chứa pyproject.toml). config.py nằm ở src/dulichviet/.
ROOT = Path(__file__).resolve().parents[2]

# Cho phép ghi đè thư mục dữ liệu khi chạy test (DULICHVIET_DATA_DIR).
_DATA_OVERRIDE = os.environ.get("DULICHVIET_DATA_DIR")
DATA_DIR = Path(_DATA_OVERRIDE) if _DATA_OVERRIDE else (ROOT / "data")

RAW_DIR = DATA_DIR / "raw"  # nguồn thô (CSV/JSON do generator sinh)
WAREHOUSE_DIR = DATA_DIR / "warehouse"  # file DuckDB
MARTS_DIR = DATA_DIR / "marts"  # parquet marts xuất ra để serving
STREAM_DIR = DATA_DIR / "stream"  # event log + live KPI snapshots
LINEAGE_PATH = DATA_DIR / "lineage.json"

DUCKDB_PATH = WAREHOUSE_DIR / "dulichviet.duckdb"

# ----- Hằng số nghiệp vụ -----
SEED = 42

# Danh mục điểm đến (English id, tên VN hiển thị).
DESTINATIONS: list[dict] = [
    {"destination_id": "HLG", "name": "Hạ Long", "region": "Bắc"},
    {"destination_id": "HOI", "name": "Hội An", "region": "Trung"},
    {"destination_id": "DLT", "name": "Đà Lạt", "region": "Nam"},
    {"destination_id": "PQC", "name": "Phú Quốc", "region": "Nam"},
    {"destination_id": "SPA", "name": "Sa Pa", "region": "Bắc"},
    {"destination_id": "DNG", "name": "Đà Nẵng", "region": "Trung"},
    {"destination_id": "NTR", "name": "Nha Trang", "region": "Trung"},
]

CHANNELS = ["web", "ios", "android"]
PAYMENT_METHODS = ["momo", "vnpay", "card", "bank_transfer"]

# Cửa sổ tumbling cho streaming KPI (giây).
WINDOW_SECONDS = 60

# Ngưỡng DQ.
DQ_MIN_BOOKINGS = 50  # batch phải có tối thiểu số booking hợp lệ
DQ_MAX_NULL_RATE = 0.0  # cột khoá không được null
DQ_MIN_REVENUE_VND = 1_000_000  # tổng doanh thu tối thiểu


def ensure_dirs() -> None:
    """Tạo toàn bộ thư mục dữ liệu nếu chưa có."""
    for d in (RAW_DIR, WAREHOUSE_DIR, MARTS_DIR, STREAM_DIR):
        d.mkdir(parents=True, exist_ok=True)
