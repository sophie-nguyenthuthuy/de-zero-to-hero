"""Fixtures cho test serving layer.

Dùng một bộ dữ liệu fixture NHỎ, deterministic (định nghĩa ngay trong code)
để có thể assert KPI CHÍNH XÁC bằng tay. Bộ dữ liệu này độc lập với
generate_data ngẫu nhiên -> số liệu kỳ vọng tính được trên giấy.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

# Cho phép import package 'serving' từ src/
SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from serving import build_duckdb, config  # noqa: E402

# ---------------------------------------------------------------------
# Bộ dữ liệu fixture cố định
# ---------------------------------------------------------------------
# Sản phẩm:
#   1 Gạo      Thực phẩm  100000
#   2 Coca     Đồ uống     50000
#   3 Bột giặt Hoá mỹ phẩm 120000
#
# Khách: 1 An (Vàng), 2 Bình (Bạc); 0 = vãng lai
# Cửa hàng: 1 CH Hà Nội, 2 CH HCM
# Nhân viên: 1 (CH1), 2 (CH2)
#
# Đơn hàng (4 đơn):
#  O1 (2026-05-01, CH1, KH1, NV1): gạo x2 (200k) + coca x1 (50k)       => 250k, 2 lines
#  O2 (2026-05-01, CH1, KH2, NV1): bột giặt x1 (120k)                  => 120k, 1 line
#  O3 (2026-05-02, CH2, KH1, NV2): coca x3 (150k)                      => 150k, 1 line
#  O4 (2026-05-02, CH2, KH0, NV2): gạo x1 (100k) + coca x2 (100k)
#                                   + bột giặt x1 (120k)               => 320k, 3 lines
#
# Tổng revenue = 250+120+150+320 = 840.000
# Số đơn = 4 ; line items = 7 ; AOV = 840000/4 = 210.000
# Basket size toàn chuỗi = 7/4 = 1.75
#   CH1: orders=2, lines=3 -> basket=1.5 ; CH2: orders=2, lines=4 -> basket=2.0
# Doanh thu theo sản phẩm:
#   Gạo  = 200k(O1)+100k(O4)              = 300.000
#   Coca = 50k(O1)+150k(O3)+100k(O4)      = 300.000
#   Bột giặt = 120k(O2)+120k(O4)          = 240.000
#   -> Top: Gạo & Coca đồng hạng 300k, Bột giặt 240k
# RFM (KH loyalty, bỏ vãng lai), as_of = max date = 2026-05-02:
#   KH1 (An):  đơn O1(05-01), O3(05-02) -> recency=0, frequency=2, monetary=250+150=400.000
#   KH2 (Bình): đơn O2(05-01)           -> recency=1, frequency=1, monetary=120.000

_PRODUCTS = [
    {"product_id": 1, "product_name": "Gạo", "category": "Thực phẩm", "unit_price": 100000},
    {"product_id": 2, "product_name": "Coca", "category": "Đồ uống", "unit_price": 50000},
    {"product_id": 3, "product_name": "Bột giặt", "category": "Hoá mỹ phẩm", "unit_price": 120000},
]
_STORES = [
    {"store_id": 1, "store_name": "CH Hà Nội", "city": "Hà Nội", "region": "Miền Bắc"},
    {"store_id": 2, "store_name": "CH HCM", "city": "TP.HCM", "region": "Miền Nam"},
]
_CUSTOMERS = [
    {"customer_id": 1, "customer_name": "An", "loyalty_tier": "Vàng"},
    {"customer_id": 2, "customer_name": "Bình", "loyalty_tier": "Bạc"},
]
_EMPLOYEES = [
    {"employee_id": 1, "employee_name": "NV1", "role": "Thu ngân", "store_id": 1},
    {"employee_id": 2, "employee_name": "NV2", "role": "Thu ngân", "store_id": 2},
]

# (order_id, date, store, customer, employee, product, qty)
_LINES = [
    ("O1", "2026-05-01", 1, 1, 1, 1, 2),
    ("O1", "2026-05-01", 1, 1, 1, 2, 1),
    ("O2", "2026-05-01", 1, 2, 1, 3, 1),
    ("O3", "2026-05-02", 2, 1, 2, 2, 3),
    ("O4", "2026-05-02", 2, 0, 2, 1, 1),
    ("O4", "2026-05-02", 2, 0, 2, 2, 2),
    ("O4", "2026-05-02", 2, 0, 2, 3, 1),
]


def _write_fixture(data_dir: Path) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    price = {p["product_id"]: p["unit_price"] for p in _PRODUCTS}

    pd.DataFrame(_STORES).to_csv(data_dir / "dim_store.csv", index=False)
    pd.DataFrame(_PRODUCTS).to_csv(data_dir / "dim_product.csv", index=False)
    pd.DataFrame(_CUSTOMERS).to_csv(data_dir / "dim_customer.csv", index=False)
    pd.DataFrame(_EMPLOYEES).to_csv(data_dir / "dim_employee.csv", index=False)

    rows = []
    for oid, d, store, cust, emp, prod, qty in _LINES:
        rows.append(
            {
                "order_id": oid,
                "order_ts": pd.Timestamp(d + " 10:00:00"),
                "order_date": pd.Timestamp(d).date(),
                "store_id": store,
                "product_id": prod,
                "customer_id": cust,
                "employee_id": emp,
                "quantity": qty,
                "unit_price": price[prod],
                "line_amount": qty * price[prod],
            }
        )
    pd.DataFrame(rows).to_parquet(data_dir / "sales_raw.parquet", index=False)


@pytest.fixture()
def serving_db(tmp_path, monkeypatch):
    """Dựng DuckDB serving DB trên bộ dữ liệu fixture cố định.

    Trả về kết nối read-only. Override mọi đường dẫn config sang tmp_path.
    """
    data_dir = tmp_path / "data"
    duckdb_path = data_dir / "serving.duckdb"

    monkeypatch.setattr(config, "DATA_DIR", data_dir)
    monkeypatch.setattr(config, "DUCKDB_PATH", duckdb_path)
    monkeypatch.setattr(config, "SALES_PARQUET", data_dir / "sales_raw.parquet")
    monkeypatch.setattr(config, "STORES_CSV", data_dir / "dim_store.csv")
    monkeypatch.setattr(config, "PRODUCTS_CSV", data_dir / "dim_product.csv")
    monkeypatch.setattr(config, "CUSTOMERS_CSV", data_dir / "dim_customer.csv")
    monkeypatch.setattr(config, "EMPLOYEES_CSV", data_dir / "dim_employee.csv")

    _write_fixture(data_dir)
    build_duckdb.build(duckdb_path=duckdb_path, regenerate=False)

    con = build_duckdb.connect(duckdb_path)
    yield con
    con.close()
