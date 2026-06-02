"""Test SILVER: làm sạch / dedupe / chuẩn hoá / quarantine — assertion chính xác."""

from __future__ import annotations

import pandas as pd

from dulichviet.transforms.silver import (
    clean_bookings,
    clean_customers,
    clean_inventory,
    clean_reviews,
)


def test_bookings_dedupe_and_quarantine(silver_frames):
    b = silver_frames["bookings"]
    # 8 booking hợp lệ sau dedupe (BK001..BK008), BK009 cancelled vẫn hợp lệ -> 9
    ids = set(b["booking_id"])
    assert "BK001" in ids
    # BK001 chỉ xuất hiện 1 lần (dedupe)
    assert (b["booking_id"] == "BK001").sum() == 1
    # bản ghi bẩn bị loại
    assert "BK010" not in ids  # amount âm
    assert "BK011" not in ids  # destination rỗng + product lạ
    assert "BK012" not in ids  # amount NaN
    # 9 booking sạch (8 confirmed + 1 cancelled)
    assert len(b) == 9


def test_bookings_standardize_destination(silver_frames):
    b = silver_frames["bookings"]
    # "halong", "hoi an", "dalat", "phu quoc" đã được canonical hoá
    dests = set(b["destination"])
    assert dests <= {"Hạ Long", "Hội An", "Đà Lạt", "Phú Quốc"}
    # amount_vnd là int
    assert pd.api.types.is_integer_dtype(b["amount_vnd"])


def test_bookings_quarantine_reasons():
    bronze = pd.DataFrame(
        [
            {
                "booking_id": "X1",
                "customer_id": "C1",
                "hotel_id": "H1",
                "tour_id": "",
                "destination": "Hạ Long",
                "product_type": "hotel",
                "nights": "1",
                "amount_vnd": "-5",
                "status": "confirmed",
                "booked_at": "2026-01-01",
            },
        ]
    )
    clean, bad = clean_bookings(bronze)
    assert len(clean) == 0
    assert len(bad) == 1
    assert "amount_vnd <= 0" in bad.iloc[0]["_reason"]


def test_inventory_scd_is_current():
    bronze = pd.DataFrame(
        [
            {
                "item_id": "H1",
                "item_type": "hotel",
                "name": "A",
                "destination": "Hạ Long",
                "capacity": "100",
                "version": "1",
            },
            {
                "item_id": "H1",
                "item_type": "hotel",
                "name": "A v2",
                "destination": "Hạ Long",
                "capacity": "120",
                "version": "2",
            },
        ]
    )
    clean, _ = clean_inventory(bronze)
    cur = clean[clean["is_current"]]
    assert len(cur) == 1
    assert cur.iloc[0]["version"] == 2
    assert cur.iloc[0]["capacity"] == 120


def test_inventory_quarantine_missing_capacity(silver_frames):
    inv = silver_frames["inventory"]
    # H06 thiếu capacity -> không có trong silver
    assert "H06" not in set(inv["item_id"])


def test_customers_email_quarantine(silver_frames):
    c = silver_frames["customers"]
    assert "C007" not in set(c["customer_id"])  # email sai định dạng
    # email được lowercased
    assert all(e == e.lower() for e in c["email"])


def test_reviews_rating_range_and_sentiment(silver_frames):
    r = silver_frames["reviews"]
    assert "R06" not in set(r["review_id"])  # rating 9 -> quarantine
    assert r["rating"].between(1, 5).all()
    # R01 rating 5 "tuyệt vời" -> positive; R03 rating 2 "tệ" -> negative
    by_id = r.set_index("review_id")["sentiment"].to_dict()
    assert by_id["R01"] == "positive"
    assert by_id["R03"] == "negative"


def test_payments_method_quarantine(silver_frames):
    p = silver_frames["payments"]
    assert "P009" not in set(p["payment_id"])  # method = bitcoin
    assert set(p["method"]) <= {"vnpay", "momo", "card", "bank"}


def test_clean_reviews_direct_quarantine():
    bronze = pd.DataFrame(
        [
            {"review_id": "Z1", "booking_id": "B", "customer_id": "C", "rating": "0", "text": "x"},
        ]
    )
    clean, bad = clean_reviews(bronze)
    assert len(clean) == 0 and len(bad) == 1


def test_customers_dedupe():
    bronze = pd.DataFrame(
        [
            {
                "customer_id": "C1",
                "full_name": "A",
                "email": "a@b.vn",
                "city": "HN",
                "signup_date": "2025-01-01",
            },
            {
                "customer_id": "C1",
                "full_name": "A",
                "email": "a@b.vn",
                "city": "HN",
                "signup_date": "2025-01-01",
            },
        ]
    )
    clean, _ = clean_customers(bronze)
    assert len(clean) == 1
