"""Sinh dữ liệu nguồn cho DuLịchViệt (tái lập được nhờ seed cố định).

Tạo ra 6 nguồn ở các định dạng khác nhau, *có chủ đích chèn bản ghi bẩn*
để DQ gate và lớp quarantine có việc để làm:

- bookings.csv     : đặt phòng/tour/vé  (CSV)
- inventory.json   : tồn kho hotel/tour (JSON mảng object)
- customers.csv    : khách hàng         (CSV)
- reviews.jsonl    : đánh giá           (JSON Lines)
- payments.csv     : thanh toán         (CSV)
- partner_feed.json: feed đối tác       (JSON, lồng nhau)

Dữ liệu được sinh *xác định* (deterministic) — các test KPI dựa vào con số
chính xác của bộ "vàng" này, nên KHÔNG dùng random ở phần lõi.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from loguru import logger

from dulichviet.config import SETTINGS

# ---------------------------------------------------------------------------
# Bộ dữ liệu "vàng" cố định. Các con số ở đây được test KPI dựa vào.
# Mỗi booking: amount_vnd (GMV), nights, destination, product_type.
# ---------------------------------------------------------------------------

_BOOKINGS = [
    # id, customer_id, hotel_id, tour_id, destination, product_type, nights, amount_vnd, status, booked_at
    ("BK001", "C001", "H01", "", "Hạ Long", "hotel", 2, 4_000_000, "confirmed", "2026-05-01"),
    ("BK002", "C002", "H02", "", "halong", "hotel", 3, 6_000_000, "confirmed", "2026-05-03"),
    ("BK003", "C003", "", "T01", "Hội An", "tour", 1, 2_000_000, "confirmed", "2026-05-05"),
    ("BK004", "C001", "H03", "", "hoi an", "hotel", 1, 1_500_000, "confirmed", "2026-05-10"),
    ("BK005", "C004", "", "T02", "Đà Lạt", "tour", 2, 3_000_000, "confirmed", "2026-05-12"),
    ("BK006", "C005", "H04", "", "dalat", "hotel", 4, 8_000_000, "confirmed", "2026-05-15"),
    ("BK007", "C002", "", "T03", "Phú Quốc", "tour", 3, 9_000_000, "confirmed", "2026-06-01"),
    ("BK008", "C006", "H05", "", "phu quoc", "hotel", 2, 5_000_000, "confirmed", "2026-06-02"),
    # cancelled -> KHÔNG tính vào GMV
    ("BK009", "C003", "H01", "", "Hạ Long", "hotel", 1, 2_000_000, "cancelled", "2026-06-02"),
    # duplicate của BK001 (cùng id) -> phải bị dedupe ở silver
    ("BK001", "C001", "H01", "", "Hạ Long", "hotel", 2, 4_000_000, "confirmed", "2026-05-01"),
    # --- BẢN GHI BẨN ---
    # amount âm -> quarantine
    ("BK010", "C004", "H02", "", "Hội An", "hotel", 1, -1_000_000, "confirmed", "2026-06-01"),
    # destination rỗng + product_type lạ -> quarantine
    ("BK011", "C999", "", "", "", "mystery", 0, 1_000_000, "confirmed", "2026-06-01"),
    # amount không phải số -> quarantine
    ("BK012", "C005", "H03", "", "Đà Lạt", "hotel", 2, "NaN", "confirmed", "2026-06-01"),
]

_INVENTORY = [
    {
        "item_id": "H01",
        "item_type": "hotel",
        "name": "Vinpearl Hạ Long",
        "destination": "Hạ Long",
        "capacity": 200,
        "version": 1,
    },
    {
        "item_id": "H02",
        "item_type": "hotel",
        "name": "Halong Bay Hotel",
        "destination": "halong",
        "capacity": 120,
        "version": 1,
    },
    {
        "item_id": "H03",
        "item_type": "hotel",
        "name": "Hội An Riverside",
        "destination": "hoi an",
        "capacity": 80,
        "version": 1,
    },
    {
        "item_id": "H04",
        "item_type": "hotel",
        "name": "Dalat Palace",
        "destination": "Đà Lạt",
        "capacity": 150,
        "version": 1,
    },
    {
        "item_id": "H05",
        "item_type": "hotel",
        "name": "Phú Quốc Resort",
        "destination": "phu quoc",
        "capacity": 300,
        "version": 1,
    },
    {
        "item_id": "T01",
        "item_type": "tour",
        "name": "Phố cổ Hội An",
        "destination": "Hội An",
        "capacity": 40,
        "version": 1,
    },
    {
        "item_id": "T02",
        "item_type": "tour",
        "name": "Săn mây Đà Lạt",
        "destination": "dalat",
        "capacity": 30,
        "version": 1,
    },
    {
        "item_id": "T03",
        "item_type": "tour",
        "name": "Lặn biển Phú Quốc",
        "destination": "Phú Quốc",
        "capacity": 25,
        "version": 1,
    },
    # bẩn: thiếu capacity -> quarantine ở silver
    {
        "item_id": "H06",
        "item_type": "hotel",
        "name": "Mystery Inn",
        "destination": "Sa Pa",
        "version": 1,
    },
]

_CUSTOMERS = [
    ("C001", "Nguyễn Văn An", "an@example.vn", "Hà Nội", "2025-01-10"),
    ("C002", "Trần Thị Bình", "binh@example.vn", "TP.HCM", "2025-02-15"),
    ("C003", "Lê Hoàng Cường", "cuong@example.vn", "Đà Nẵng", "2025-03-20"),
    ("C004", "Phạm Thị Dung", "dung@example.vn", "Hải Phòng", "2026-04-01"),
    ("C005", "Vũ Minh Đức", "duc@example.vn", "Cần Thơ", "2026-05-01"),
    ("C006", "Đỗ Thị Hoa", "hoa@example.vn", "Huế", "2026-05-20"),
    # bẩn: email sai định dạng -> quarantine
    ("C007", "Bùi Văn Lỗi", "khong-phai-email", "Nha Trang", "2026-05-25"),
]

_REVIEWS = [
    {
        "review_id": "R01",
        "booking_id": "BK001",
        "customer_id": "C001",
        "rating": 5,
        "text": "Tuyệt vời, sẽ quay lại",
    },
    {
        "review_id": "R02",
        "booking_id": "BK002",
        "customer_id": "C002",
        "rating": 4,
        "text": "Khá tốt, sạch sẽ",
    },
    {
        "review_id": "R03",
        "booking_id": "BK003",
        "customer_id": "C003",
        "rating": 2,
        "text": "Tệ, dịch vụ chậm và bẩn",
    },
    {
        "review_id": "R04",
        "booking_id": "BK005",
        "customer_id": "C004",
        "rating": 5,
        "text": "Cảnh đẹp, hài lòng",
    },
    {
        "review_id": "R05",
        "booking_id": "BK007",
        "customer_id": "C002",
        "rating": 1,
        "text": "Thất vọng, không như quảng cáo",
    },
    # bẩn: rating ngoài [1,5] -> quarantine
    {"review_id": "R06", "booking_id": "BK006", "customer_id": "C005", "rating": 9, "text": "spam"},
]

_PAYMENTS = [
    # payment_id, booking_id, method, amount_vnd, status
    ("P001", "BK001", "vnpay", 4_000_000, "success"),
    ("P002", "BK002", "momo", 6_000_000, "success"),
    ("P003", "BK003", "vnpay", 2_000_000, "success"),
    ("P004", "BK004", "card", 1_500_000, "success"),
    ("P005", "BK005", "momo", 3_000_000, "success"),
    ("P006", "BK006", "vnpay", 8_000_000, "success"),
    ("P007", "BK007", "card", 9_000_000, "success"),
    ("P008", "BK008", "momo", 5_000_000, "success"),
    # bẩn: method không hợp lệ -> quarantine
    ("P009", "BK009", "bitcoin", 2_000_000, "success"),
]

_PARTNER_FEED = {
    "partner": "AgodaVN",
    "generated_at": "2026-06-01T00:00:00",
    "offers": [
        {"offer_id": "O01", "item_id": "H01", "destination": "Hạ Long", "discount_pct": 10},
        {"offer_id": "O02", "item_id": "H04", "destination": "dalat", "discount_pct": 15},
        {"offer_id": "O03", "item_id": "T03", "destination": "phu quoc", "discount_pct": 20},
        # bẩn: discount_pct > 100 -> quarantine
        {"offer_id": "O04", "item_id": "H02", "destination": "Hạ Long", "discount_pct": 150},
    ],
}


def _write_csv(path: Path, header: list[str], rows: list[tuple]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in rows:
            w.writerow(r)


def generate_all() -> dict[str, Path]:
    """Sinh toàn bộ nguồn, trả về map tên -> đường dẫn."""
    s = SETTINGS
    s.ensure_dirs()
    raw = s.raw_dir
    out: dict[str, Path] = {}

    bookings_path = raw / "bookings.csv"
    _write_csv(
        bookings_path,
        [
            "booking_id",
            "customer_id",
            "hotel_id",
            "tour_id",
            "destination",
            "product_type",
            "nights",
            "amount_vnd",
            "status",
            "booked_at",
        ],
        _BOOKINGS,
    )
    out["bookings"] = bookings_path

    inv_path = raw / "inventory.json"
    inv_path.write_text(json.dumps(_INVENTORY, ensure_ascii=False, indent=2), encoding="utf-8")
    out["inventory"] = inv_path

    cust_path = raw / "customers.csv"
    _write_csv(
        cust_path,
        ["customer_id", "full_name", "email", "city", "signup_date"],
        _CUSTOMERS,
    )
    out["customers"] = cust_path

    rev_path = raw / "reviews.jsonl"
    with rev_path.open("w", encoding="utf-8") as f:
        for r in _REVIEWS:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    out["reviews"] = rev_path

    pay_path = raw / "payments.csv"
    _write_csv(
        pay_path,
        ["payment_id", "booking_id", "method", "amount_vnd", "status"],
        _PAYMENTS,
    )
    out["payments"] = pay_path

    feed_path = raw / "partner_feed.json"
    feed_path.write_text(json.dumps(_PARTNER_FEED, ensure_ascii=False, indent=2), encoding="utf-8")
    out["partner_feed"] = feed_path

    logger.info("Đã sinh {} nguồn tại {}", len(out), raw)
    return out


if __name__ == "__main__":  # pragma: no cover
    for name, p in generate_all().items():
        print(f"{name:14s} -> {p}")
