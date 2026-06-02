"""Lớp SILVER: làm sạch, ép kiểu, dedupe, chuẩn hoá, tách quarantine.

Nguyên tắc:
  - Mỗi bảng có hàm clean_<table>(bronze_df) -> (clean_df, quarantine_df).
  - clean_df: đã typecast, chuẩn hoá điểm đến/tiền, đã dedupe, đủ điều kiện.
  - quarantine_df: các bản ghi bẩn + cột _reason giải thích vì sao bị loại.
  - Inventory dùng SCD-ish: giữ version, đánh dấu is_current.

Các quy tắc ở đây được test_silver kiểm tra với assertion CHÍNH XÁC.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
from loguru import logger

from dulichviet.config import SETTINGS, canon_destination

VALID_PRODUCT_TYPES = {"hotel", "tour", "ticket"}
VALID_PAYMENT_METHODS = {"vnpay", "momo", "card", "bank"}
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _to_int(val) -> int | None:
    try:
        # loại bỏ ".0" nếu có
        return int(float(str(val)))
    except (ValueError, TypeError):
        return None


def _quarantine(rows: list[dict], reason: str) -> list[dict]:
    for r in rows:
        r["_reason"] = reason
    return rows


# ---------------------------------------------------------------------------
# BOOKINGS
# ---------------------------------------------------------------------------
def clean_bookings(bronze: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    good: list[dict] = []
    bad: list[dict] = []

    for _, row in bronze.iterrows():
        rec = row.to_dict()
        amount = _to_int(rec.get("amount_vnd"))
        nights = _to_int(rec.get("nights"))
        dest = canon_destination(rec.get("destination"))
        ptype = str(rec.get("product_type") or "").strip().lower()

        if amount is None:
            bad.append({**rec, "_reason": "amount_vnd không phải số"})
            continue
        if amount <= 0:
            bad.append({**rec, "_reason": "amount_vnd <= 0"})
            continue
        if ptype not in VALID_PRODUCT_TYPES:
            bad.append({**rec, "_reason": f"product_type không hợp lệ: {ptype}"})
            continue
        if dest is None:
            bad.append({**rec, "_reason": "destination không nhận diện"})
            continue

        good.append(
            {
                "booking_id": str(rec["booking_id"]).strip(),
                "customer_id": str(rec["customer_id"]).strip(),
                "hotel_id": str(rec.get("hotel_id") or "").strip() or None,
                "tour_id": str(rec.get("tour_id") or "").strip() or None,
                "destination": dest,
                "product_type": ptype,
                "nights": nights if nights is not None else 0,
                "amount_vnd": amount,
                "status": str(rec.get("status") or "").strip().lower(),
                "booked_at": str(rec.get("booked_at") or "").strip(),
                "booked_month": str(rec.get("booked_at") or "")[:7],
            }
        )

    clean = pd.DataFrame(good)
    # Dedupe theo booking_id, giữ bản ghi đầu tiên (ổn định, deterministic).
    before = len(clean)
    if not clean.empty:
        clean = clean.drop_duplicates(subset=["booking_id"], keep="first").reset_index(drop=True)
    logger.info(
        "silver[bookings]: {} sạch ({} sau dedupe), {} quarantine", before, len(clean), len(bad)
    )
    return clean, pd.DataFrame(bad)


# ---------------------------------------------------------------------------
# INVENTORY (SCD-ish)
# ---------------------------------------------------------------------------
def clean_inventory(bronze: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    good: list[dict] = []
    bad: list[dict] = []
    for _, row in bronze.iterrows():
        rec = row.to_dict()
        cap = _to_int(rec.get("capacity"))
        dest = canon_destination(rec.get("destination"))
        if cap is None:
            bad.append({**rec, "_reason": "capacity thiếu/không hợp lệ"})
            continue
        if dest is None:
            bad.append({**rec, "_reason": "destination không nhận diện"})
            continue
        good.append(
            {
                "item_id": str(rec["item_id"]).strip(),
                "item_type": str(rec.get("item_type") or "").strip().lower(),
                "name": str(rec.get("name") or "").strip(),
                "destination": dest,
                "capacity": cap,
                "version": _to_int(rec.get("version")) or 1,
            }
        )
    clean = pd.DataFrame(good)
    if not clean.empty:
        # SCD-ish: với mỗi item_id, version cao nhất là is_current.
        clean = clean.sort_values(["item_id", "version"]).reset_index(drop=True)
        max_ver = clean.groupby("item_id")["version"].transform("max")
        clean["is_current"] = clean["version"] == max_ver
    logger.info("silver[inventory]: {} sạch, {} quarantine", len(clean), len(bad))
    return clean, pd.DataFrame(bad)


# ---------------------------------------------------------------------------
# CUSTOMERS
# ---------------------------------------------------------------------------
def clean_customers(bronze: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    good: list[dict] = []
    bad: list[dict] = []
    for _, row in bronze.iterrows():
        rec = row.to_dict()
        email = str(rec.get("email") or "").strip()
        if not _EMAIL_RE.match(email):
            bad.append({**rec, "_reason": "email sai định dạng"})
            continue
        good.append(
            {
                "customer_id": str(rec["customer_id"]).strip(),
                "full_name": str(rec.get("full_name") or "").strip(),
                "email": email.lower(),
                "city": str(rec.get("city") or "").strip(),
                "signup_date": str(rec.get("signup_date") or "").strip(),
                "signup_month": str(rec.get("signup_date") or "")[:7],
            }
        )
    clean = pd.DataFrame(good)
    if not clean.empty:
        clean = clean.drop_duplicates(subset=["customer_id"], keep="first").reset_index(drop=True)
    logger.info("silver[customers]: {} sạch, {} quarantine", len(clean), len(bad))
    return clean, pd.DataFrame(bad)


# ---------------------------------------------------------------------------
# REVIEWS
# ---------------------------------------------------------------------------
_NEG_WORDS = {"tệ", "chậm", "bẩn", "thất vọng", "không như", "kém", "dở"}
_POS_WORDS = {"tuyệt", "tốt", "đẹp", "hài lòng", "sạch", "quay lại"}


def _sentiment(text: str, rating: int) -> str:
    t = str(text).lower()
    neg = any(w in t for w in _NEG_WORDS)
    pos = any(w in t for w in _POS_WORDS)
    if rating >= 4 and not neg:
        return "positive"
    if rating <= 2 or neg and not pos:
        return "negative"
    return "neutral"


def clean_reviews(bronze: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    good: list[dict] = []
    bad: list[dict] = []
    for _, row in bronze.iterrows():
        rec = row.to_dict()
        rating = _to_int(rec.get("rating"))
        if rating is None or not (1 <= rating <= 5):
            bad.append({**rec, "_reason": "rating ngoài khoảng [1,5]"})
            continue
        good.append(
            {
                "review_id": str(rec["review_id"]).strip(),
                "booking_id": str(rec.get("booking_id") or "").strip(),
                "customer_id": str(rec.get("customer_id") or "").strip(),
                "rating": rating,
                "text": str(rec.get("text") or "").strip(),
                "sentiment": _sentiment(rec.get("text"), rating),
            }
        )
    clean = pd.DataFrame(good)
    logger.info("silver[reviews]: {} sạch, {} quarantine", len(clean), len(bad))
    return clean, pd.DataFrame(bad)


# ---------------------------------------------------------------------------
# PAYMENTS
# ---------------------------------------------------------------------------
def clean_payments(bronze: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    good: list[dict] = []
    bad: list[dict] = []
    for _, row in bronze.iterrows():
        rec = row.to_dict()
        amount = _to_int(rec.get("amount_vnd"))
        method = str(rec.get("method") or "").strip().lower()
        if amount is None or amount <= 0:
            bad.append({**rec, "_reason": "amount_vnd không hợp lệ"})
            continue
        if method not in VALID_PAYMENT_METHODS:
            bad.append({**rec, "_reason": f"method không hợp lệ: {method}"})
            continue
        good.append(
            {
                "payment_id": str(rec["payment_id"]).strip(),
                "booking_id": str(rec.get("booking_id") or "").strip(),
                "method": method,
                "amount_vnd": amount,
                "status": str(rec.get("status") or "").strip().lower(),
            }
        )
    clean = pd.DataFrame(good)
    logger.info("silver[payments]: {} sạch, {} quarantine", len(clean), len(bad))
    return clean, pd.DataFrame(bad)


# ---------------------------------------------------------------------------
# PARTNER FEED
# ---------------------------------------------------------------------------
def clean_partner_feed(bronze: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    good: list[dict] = []
    bad: list[dict] = []
    for _, row in bronze.iterrows():
        rec = row.to_dict()
        disc = _to_int(rec.get("discount_pct"))
        dest = canon_destination(rec.get("destination"))
        if disc is None or not (0 <= disc <= 100):
            bad.append({**rec, "_reason": "discount_pct ngoài [0,100]"})
            continue
        if dest is None:
            bad.append({**rec, "_reason": "destination không nhận diện"})
            continue
        good.append(
            {
                "offer_id": str(rec["offer_id"]).strip(),
                "item_id": str(rec.get("item_id") or "").strip(),
                "destination": dest,
                "discount_pct": disc,
                "partner": str(rec.get("partner") or "").strip(),
            }
        )
    clean = pd.DataFrame(good)
    logger.info("silver[partner_feed]: {} sạch, {} quarantine", len(clean), len(bad))
    return clean, pd.DataFrame(bad)


_CLEANERS = {
    "bookings": clean_bookings,
    "inventory": clean_inventory,
    "customers": clean_customers,
    "reviews": clean_reviews,
    "payments": clean_payments,
    "partner_feed": clean_partner_feed,
}


def build_silver(
    bronze_dir: Path | None = None,
    silver_dir: Path | None = None,
    quarantine_dir: Path | None = None,
) -> dict[str, Path]:
    """Đọc bronze parquet -> làm sạch -> ghi silver parquet + quarantine parquet."""
    s = SETTINGS
    bronze_dir = bronze_dir or s.bronze_dir
    silver_dir = silver_dir or s.silver_dir
    quarantine_dir = quarantine_dir or s.quarantine_dir
    silver_dir.mkdir(parents=True, exist_ok=True)
    quarantine_dir.mkdir(parents=True, exist_ok=True)

    out: dict[str, Path] = {}
    for name, cleaner in _CLEANERS.items():
        bronze_df = pd.read_parquet(bronze_dir / f"{name}.parquet")
        clean_df, quar_df = cleaner(bronze_df)
        spath = silver_dir / f"{name}.parquet"
        clean_df.to_parquet(spath, index=False)
        out[name] = spath
        if not quar_df.empty:
            quar_df.to_parquet(quarantine_dir / f"{name}_bad.parquet", index=False)
    return out
