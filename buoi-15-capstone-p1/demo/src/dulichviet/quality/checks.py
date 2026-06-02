"""Data Quality checks chạy trên SILVER (sau khi đã làm sạch).

Phân loại:
  - severity="hard": vi phạm -> DQ GATE FAIL -> orchestrator chặn gold.
  - severity="soft": chỉ cảnh báo, vẫn cho chạy tiếp.

Loại rule:
  - schema       : đủ các cột bắt buộc.
  - range        : giá trị nằm trong khoảng hợp lệ.
  - referential  : khoá ngoại tồn tại ở bảng cha.
  - freshness    : dữ liệu không quá cũ so với run_date.
  - not_null     : cột không được rỗng.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import pandas as pd

from dulichviet.config import SETTINGS


@dataclass
class CheckResult:
    name: str
    severity: str  # "hard" | "soft"
    passed: bool
    detail: str = ""


@dataclass
class DQReport:
    results: list[CheckResult] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        """Gate pass nếu KHÔNG có rule hard nào fail."""
        return all(r.passed for r in self.results if r.severity == "hard")

    @property
    def n_hard_failures(self) -> int:
        return sum(1 for r in self.results if r.severity == "hard" and not r.passed)

    def add(self, name: str, severity: str, passed: bool, detail: str = "") -> None:
        self.results.append(CheckResult(name, severity, passed, detail))

    def to_dict(self) -> dict:
        return {
            "passed": self.passed,
            "n_hard_failures": self.n_hard_failures,
            "checks": [
                {"name": r.name, "severity": r.severity, "passed": r.passed, "detail": r.detail}
                for r in self.results
            ],
        }


def _has_cols(df: pd.DataFrame, cols: list[str]) -> tuple[bool, str]:
    missing = [c for c in cols if c not in df.columns]
    return (not missing, f"thiếu cột: {missing}" if missing else "ok")


def run_quality_checks(silver: dict[str, pd.DataFrame], run_date: str | None = None) -> DQReport:
    """Chạy toàn bộ DQ rule trên các bảng silver. Trả về DQReport."""
    rep = DQReport()
    run_date = run_date or SETTINGS.run_date

    bookings = silver["bookings"]
    inventory = silver["inventory"]
    customers = silver["customers"]
    payments = silver["payments"]
    reviews = silver["reviews"]

    # --- schema (hard) ---
    ok, detail = _has_cols(bookings, ["booking_id", "amount_vnd", "destination", "status"])
    rep.add("schema.bookings", "hard", ok, detail)
    ok, detail = _has_cols(inventory, ["item_id", "capacity", "is_current"])
    rep.add("schema.inventory", "hard", ok, detail)

    # --- not_null (hard) ---
    if "booking_id" in bookings:
        n = bookings["booking_id"].isna().sum() + (bookings["booking_id"] == "").sum()
        rep.add("not_null.bookings.booking_id", "hard", n == 0, f"{n} rỗng")

    # --- range (hard): amount > 0 ---
    if "amount_vnd" in bookings and len(bookings):
        bad = (bookings["amount_vnd"] <= 0).sum()
        rep.add("range.bookings.amount_positive", "hard", bad == 0, f"{bad} <= 0")
    if "rating" in reviews and len(reviews):
        bad = (~reviews["rating"].between(1, 5)).sum()
        rep.add("range.reviews.rating_1_5", "hard", bad == 0, f"{bad} ngoài [1,5]")

    # --- referential (hard): payments.booking_id phải có trong bookings ---
    if len(payments) and "booking_id" in payments and "booking_id" in bookings:
        valid_ids = set(bookings["booking_id"])
        orphan = (~payments["booking_id"].isin(valid_ids)).sum()
        rep.add("ref.payments.booking_id", "hard", orphan == 0, f"{orphan} mồ côi")

    # --- referential (soft): bookings.customer_id nên có trong customers ---
    if len(bookings) and "customer_id" in bookings and "customer_id" in customers:
        valid_cust = set(customers["customer_id"])
        orphan = (~bookings["customer_id"].isin(valid_cust)).sum()
        rep.add("ref.bookings.customer_id", "soft", orphan == 0, f"{orphan} không khớp customer")

    # --- freshness (soft): có booking nào trong vòng 60 ngày trước run_date ---
    if len(bookings) and "booked_at" in bookings:
        try:
            rd = date.fromisoformat(run_date)
            latest = pd.to_datetime(bookings["booked_at"], errors="coerce").max()
            fresh = latest is not pd.NaT and (rd - latest.date()).days <= 60
            rep.add("freshness.bookings", "soft", bool(fresh), f"booking mới nhất: {latest}")
        except (ValueError, TypeError):
            rep.add("freshness.bookings", "soft", False, "không parse được booked_at")

    return rep
