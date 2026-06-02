#!/usr/bin/env python3
"""Sinh dữ liệu RAW cho sàn TMĐT "ChợOnline" -> ghi ra seeds/raw_*.csv.

Các bảng nguồn:
  - raw_sellers   : người bán
  - raw_buyers    : người mua
  - raw_products  : sản phẩm
  - raw_orders    : đơn hàng
  - raw_order_items: dòng hàng trong đơn
  - raw_payments  : thanh toán
  - raw_shipments : vận chuyển

Dữ liệu cố tình "bẩn" một chút (khoảng trắng thừa, chữ hoa/thường, NULL)
để tầng staging thể hiện việc làm sạch. Dùng seed=42 cho tái lập.
"""
import csv
import os
import random
from datetime import date, datetime, timedelta

random.seed(42)

HERE = os.path.dirname(os.path.abspath(__file__))
SEEDS = os.path.join(HERE, "..", "seeds")
os.makedirs(SEEDS, exist_ok=True)

# ---- Tham số quy mô ----
N_SELLERS = 30
N_BUYERS = 200
N_PRODUCTS = 150
N_ORDERS = 1200

CATEGORIES = [
    "thoi_trang", "dien_tu", "gia_dung", "my_pham",
    "thuc_pham", "sach", "the_thao", "me_be",
]
CITIES = ["Hà Nội", "TP.HCM", "Đà Nẵng", "Hải Phòng", "Cần Thơ", "Huế", "Nha Trang"]
ORDER_STATUS = ["completed", "completed", "completed", "cancelled", "returned", "pending"]
PAY_METHODS = ["cod", "momo", "zalopay", "vnpay", "bank_transfer"]
PAY_STATUS = ["paid", "paid", "paid", "failed", "refunded"]
SHIP_STATUS = ["delivered", "delivered", "in_transit", "returned", "lost"]
CARRIERS = ["GHN", "GHTK", "Viettel Post", "J&T", "SPX"]

FIRST = ["Anh", "Bình", "Châu", "Dũng", "Hà", "Hùng", "Lan", "Linh",
         "Minh", "Nam", "Ngọc", "Phương", "Quang", "Trang", "Tú", "Vân"]
LAST = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Huỳnh", "Vũ", "Đặng", "Bùi", "Đỗ"]

START = date(2024, 1, 1)
DAYS = 365


def rand_date():
    return START + timedelta(days=random.randint(0, DAYS - 1))


def rand_name():
    return f"{random.choice(LAST)} {random.choice(FIRST)}"


def write_csv(name, header, rows):
    path = os.path.join(SEEDS, name)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"  -> {name}: {len(rows)} dòng")


def main():
    print("Sinh dữ liệu RAW ChợOnline...")

    # --- Sellers ---
    sellers = []
    for i in range(1, N_SELLERS + 1):
        sid = f"S{i:04d}"
        # cố tình thêm khoảng trắng/độ hoa lộn xộn ở vài record
        name = f"Shop {rand_name()}"
        if i % 5 == 0:
            name = "  " + name.upper() + "  "
        sellers.append([
            sid, name, random.choice(CITIES),
            rand_date().isoformat(),
            random.choice(["active", "active", "active", "suspended"]),
        ])
    write_csv("raw_sellers.csv",
              ["seller_id", "seller_name", "city", "joined_at", "status"],
              sellers)

    # --- Buyers ---
    buyers = []
    for i in range(1, N_BUYERS + 1):
        bid = f"B{i:05d}"
        buyers.append([
            bid, rand_name(), random.choice(CITIES),
            rand_date().isoformat(),
        ])
    write_csv("raw_buyers.csv",
              ["buyer_id", "buyer_name", "city", "signup_at"],
              buyers)

    # --- Products ---
    products = []
    for i in range(1, N_PRODUCTS + 1):
        pid = f"P{i:05d}"
        sid = f"S{random.randint(1, N_SELLERS):04d}"
        cat = random.choice(CATEGORIES)
        # giá đơn vị VND (lưu dạng "đồng/cents giả lập" = đồng * 100 để minh hoạ macro)
        price_cents = random.randint(20_000, 5_000_000) * 100
        products.append([
            pid, sid, f"SP {cat} {i}", cat.upper() if i % 7 == 0 else cat,
            price_cents,
            random.choice(["available", "available", "out_of_stock"]),
        ])
    write_csv("raw_products.csv",
              ["product_id", "seller_id", "product_name", "category",
               "unit_price_cents", "status"],
              products)

    # --- Orders + Order Items + Payments + Shipments ---
    orders, items, payments, shipments = [], [], [], []
    item_no = 1
    for i in range(1, N_ORDERS + 1):
        oid = f"O{i:06d}"
        bid = f"B{random.randint(1, N_BUYERS):05d}"
        odate = rand_date()
        status = random.choice(ORDER_STATUS)
        orders.append([
            oid, bid, odate.isoformat(), status,
            random.choice(["web", "app", "app"]),
        ])

        # 1..4 dòng hàng / đơn
        n_items = random.randint(1, 4)
        for _ in range(n_items):
            pid = f"P{random.randint(1, N_PRODUCTS):05d}"
            qty = random.randint(1, 5)
            unit = random.randint(20_000, 5_000_000) * 100
            items.append([
                f"OI{item_no:07d}", oid, pid, qty, unit,
            ])
            item_no += 1

        # payment (đôi khi NULL method để test)
        pstatus = "refunded" if status in ("cancelled", "returned") and random.random() < 0.6 else random.choice(PAY_STATUS)
        method = random.choice(PAY_METHODS)
        if random.random() < 0.02:
            method = ""  # NULL
        payments.append([
            f"PAY{i:06d}", oid, method, pstatus,
            (odate + timedelta(minutes=random.randint(1, 120))).isoformat(),
        ])

        # shipment
        sstatus = "returned" if status == "returned" else random.choice(SHIP_STATUS)
        shipments.append([
            f"SH{i:06d}", oid, random.choice(CARRIERS), sstatus,
            (odate + timedelta(days=random.randint(1, 7))).isoformat(),
        ])

    write_csv("raw_orders.csv",
              ["order_id", "buyer_id", "order_date", "order_status", "channel"],
              orders)
    write_csv("raw_order_items.csv",
              ["order_item_id", "order_id", "product_id", "quantity",
               "unit_price_cents"],
              items)
    write_csv("raw_payments.csv",
              ["payment_id", "order_id", "payment_method", "payment_status",
               "paid_at"],
              payments)
    write_csv("raw_shipments.csv",
              ["shipment_id", "order_id", "carrier", "shipment_status",
               "shipped_at"],
              shipments)

    print(f"Xong. Sinh {len(orders)} đơn, {len(items)} dòng hàng @ {datetime.now():%H:%M:%S}")


if __name__ == "__main__":
    main()
