"""Sinh dữ liệu bán hàng VN cho chuỗi mini-mart SiêuThịMini.

Xuất ra:
- dim_store.csv, dim_product.csv, dim_customer.csv, dim_employee.csv
- sales_raw.parquet  (line items - 1 dòng = 1 sản phẩm trong 1 đơn)

Dữ liệu deterministic theo seed để test khẳng định KPI chính xác.
Chạy:  python -m serving.generate_data
"""

from __future__ import annotations

import random
from datetime import date, datetime, timedelta

import pandas as pd

from . import config

# ---- Catalog sản phẩm: (tên, ngành hàng, đơn giá VND) ----
PRODUCT_CATALOG = [
    ("Gạo ST25 5kg", "Thực phẩm", 165000),
    ("Trứng gà hộp 10", "Thực phẩm", 38000),
    ("Mì gói Hảo Hảo thùng", "Thực phẩm", 110000),
    ("Dầu ăn Tường An 1L", "Thực phẩm", 52000),
    ("Nước mắm Nam Ngư 500ml", "Thực phẩm", 35000),
    ("Coca-Cola lốc 6", "Đồ uống", 54000),
    ("Trà xanh 0 độ chai", "Đồ uống", 10000),
    ("Cà phê G7 hộp 21", "Đồ uống", 62000),
    ("Bia Sài Gòn lốc 6", "Đồ uống", 78000),
    ("Sữa Vinamilk lốc 4", "Đồ uống", 32000),
    ("Nước rửa chén Sunlight", "Hoá mỹ phẩm", 28000),
    ("Bột giặt Omo 2.4kg", "Hoá mỹ phẩm", 135000),
    ("Dầu gội Clear 650ml", "Hoá mỹ phẩm", 119000),
    ("Kem đánh răng PS", "Hoá mỹ phẩm", 24000),
    ("Giấy vệ sinh lốc 10", "Đồ gia dụng", 65000),
    ("Khăn giấy hộp", "Đồ gia dụng", 18000),
    ("Pin AA vỉ 4", "Đồ gia dụng", 22000),
    ("Bánh Choco-Pie hộp", "Bánh kẹo", 45000),
    ("Kẹo Alpenliebe gói", "Bánh kẹo", 15000),
    ("Snack Oishi gói", "Bánh kẹo", 8000),
]

EMPLOYEES = [
    (1, "Nguyễn Văn An", "Thu ngân", 1),
    (2, "Trần Thị Bình", "Thu ngân", 1),
    (3, "Lê Văn Cường", "Thu ngân", 2),
    (4, "Phạm Thị Dung", "Thu ngân", 2),
    (5, "Hoàng Văn Em", "Thu ngân", 3),
    (6, "Vũ Thị Phương", "Thu ngân", 4),
]

CUSTOMER_NAMES = [
    "Đỗ Minh Quân",
    "Bùi Thu Hà",
    "Ngô Văn Sơn",
    "Đặng Thị Lan",
    "Lý Hoàng Nam",
    "Mai Thị Hoa",
    "Phan Văn Tú",
    "Trịnh Thu Trang",
    "Dương Văn Kiên",
    "Hồ Thị Mai",
    "Tạ Văn Long",
    "Cao Thị Nhung",
]


def _build_dims() -> dict[str, pd.DataFrame]:
    dim_store = pd.DataFrame(config.STORES)

    products = []
    for i, (name, cat, price) in enumerate(PRODUCT_CATALOG, start=1):
        products.append(
            {"product_id": i, "product_name": name, "category": cat, "unit_price": price}
        )
    dim_product = pd.DataFrame(products)

    customers = []
    for i, name in enumerate(CUSTOMER_NAMES, start=1):
        # tier loyalty deterministic theo id
        tier = ["Vàng", "Bạc", "Thường"][i % 3]
        customers.append({"customer_id": i, "customer_name": name, "loyalty_tier": tier})
    dim_customer = pd.DataFrame(customers)

    dim_employee = pd.DataFrame(
        EMPLOYEES, columns=["employee_id", "employee_name", "role", "store_id"]
    )

    return {
        "dim_store": dim_store,
        "dim_product": dim_product,
        "dim_customer": dim_customer,
        "dim_employee": dim_employee,
    }


def _build_sales(
    dims: dict[str, pd.DataFrame],
    seed: int,
    n_days: int,
    n_orders_per_day: int,
    date_start: str,
) -> pd.DataFrame:
    rng = random.Random(seed)
    start = datetime.strptime(date_start, "%Y-%m-%d").date()

    product_ids = dims["dim_product"]["product_id"].tolist()
    price_map = dict(
        zip(dims["dim_product"]["product_id"], dims["dim_product"]["unit_price"], strict=True)
    )
    emp_by_store: dict[int, list[int]] = {}
    for _, r in dims["dim_employee"].iterrows():
        emp_by_store.setdefault(int(r["store_id"]), []).append(int(r["employee_id"]))
    store_ids = dims["dim_store"]["store_id"].tolist()
    customer_ids = dims["dim_customer"]["customer_id"].tolist()

    rows = []
    order_seq = 0
    for d in range(n_days):
        the_day: date = start + timedelta(days=d)
        for _ in range(n_orders_per_day):
            order_seq += 1
            order_id = f"O{order_seq:07d}"
            store_id = rng.choice(store_ids)
            employee_id = rng.choice(emp_by_store[store_id])
            # 60% đơn có khách loyalty, 40% khách vãng lai (customer_id = 0 / NULL)
            customer_id = rng.choice(customer_ids) if rng.random() < 0.6 else 0
            n_lines = rng.randint(1, 5)
            chosen = rng.sample(product_ids, k=n_lines)
            for pid in chosen:
                qty = rng.randint(1, 4)
                unit_price = price_map[pid]
                rows.append(
                    {
                        "order_id": order_id,
                        "order_ts": datetime.combine(
                            the_day,
                            datetime.min.time(),
                        )
                        + timedelta(hours=rng.randint(7, 21), minutes=rng.randint(0, 59)),
                        "order_date": the_day,
                        "store_id": store_id,
                        "product_id": pid,
                        "customer_id": customer_id,
                        "employee_id": employee_id,
                        "quantity": qty,
                        "unit_price": unit_price,
                        "line_amount": qty * unit_price,
                    }
                )
    return pd.DataFrame(rows)


def generate(
    seed: int = config.DEFAULT_SEED,
    n_days: int = config.DEFAULT_N_DAYS,
    n_orders_per_day: int = config.DEFAULT_N_ORDERS_PER_DAY,
    date_start: str = config.DATE_START,
) -> dict[str, pd.DataFrame]:
    """Sinh dims + sales, ghi ra DATA_DIR, trả về dict DataFrame."""
    config.ensure_dirs()
    dims = _build_dims()
    sales = _build_sales(dims, seed, n_days, n_orders_per_day, date_start)

    dims["dim_store"].to_csv(config.STORES_CSV, index=False)
    dims["dim_product"].to_csv(config.PRODUCTS_CSV, index=False)
    dims["dim_customer"].to_csv(config.CUSTOMERS_CSV, index=False)
    dims["dim_employee"].to_csv(config.EMPLOYEES_CSV, index=False)
    sales.to_parquet(config.SALES_PARQUET, index=False)

    return {**dims, "sales": sales}


def main() -> None:
    out = generate()
    sales = out["sales"]
    print(
        f"[generate_data] Sinh {len(sales):,} line items, "
        f"{sales['order_id'].nunique():,} đơn -> {config.DATA_DIR}"
    )


if __name__ == "__main__":
    main()
