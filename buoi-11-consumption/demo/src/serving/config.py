"""Cấu hình tập trung cho serving layer.

Mọi đường dẫn được suy ra từ ROOT_DIR để chạy được ở mọi nơi (CI, local, container).
"""

from __future__ import annotations

import os
from pathlib import Path

# Thư mục gốc của demo (buoi-11-consumption/demo)
ROOT_DIR = Path(__file__).resolve().parents[2]

# Nơi chứa dữ liệu sinh ra + file DuckDB
DATA_DIR = Path(os.getenv("SERVING_DATA_DIR", ROOT_DIR / "data"))
DUCKDB_PATH = Path(os.getenv("DUCKDB_PATH", DATA_DIR / "serving.duckdb"))

# Đường dẫn các file dữ liệu thô (raw) sinh ra
SALES_PARQUET = DATA_DIR / "sales_raw.parquet"
STORES_CSV = DATA_DIR / "dim_store.csv"
PRODUCTS_CSV = DATA_DIR / "dim_product.csv"
CUSTOMERS_CSV = DATA_DIR / "dim_customer.csv"
EMPLOYEES_CSV = DATA_DIR / "dim_employee.csv"

# SQL dựng star schema cho DuckDB
DUCKDB_BUILD_SQL = ROOT_DIR / "sql" / "duckdb" / "build_star.sql"

# Tham số sinh dữ liệu (mặc định - test override bằng seed cố định)
DEFAULT_SEED = 42
DEFAULT_N_DAYS = 30  # số ngày bán hàng
DEFAULT_N_ORDERS_PER_DAY = 120  # số đơn / ngày (toàn chuỗi)

# Ngày bắt đầu dải dữ liệu (chuỗi YYYY-MM-DD)
DATE_START = os.getenv("SERVING_DATE_START", "2026-05-01")

# Danh mục ngành hàng (category) cho mini-mart VN
CATEGORIES = [
    "Thực phẩm",
    "Đồ uống",
    "Hoá mỹ phẩm",
    "Đồ gia dụng",
    "Bánh kẹo",
]

# Các cửa hàng trong chuỗi SiêuThịMini
STORES = [
    {"store_id": 1, "store_name": "SiêuThịMini Cầu Giấy", "city": "Hà Nội", "region": "Miền Bắc"},
    {"store_id": 2, "store_name": "SiêuThịMini Quận 1", "city": "TP.HCM", "region": "Miền Nam"},
    {
        "store_id": 3,
        "store_name": "SiêuThịMini Hải Châu",
        "city": "Đà Nẵng",
        "region": "Miền Trung",
    },
    {"store_id": 4, "store_name": "SiêuThịMini Ninh Kiều", "city": "Cần Thơ", "region": "Miền Nam"},
]


def ensure_dirs() -> None:
    """Tạo thư mục data nếu chưa có."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
