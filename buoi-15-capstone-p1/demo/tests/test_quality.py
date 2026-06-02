"""Test DQ gate: pass với dữ liệu tốt, fail với dữ liệu vi phạm rule cứng."""

from __future__ import annotations

import pandas as pd

from dulichviet.quality.checks import run_quality_checks


def _good_silver(silver_frames) -> dict[str, pd.DataFrame]:
    return {k: v.copy() for k, v in silver_frames.items()}


def test_dq_passes_on_clean_silver(silver_frames):
    rep = run_quality_checks(_good_silver(silver_frames), run_date="2026-06-01")
    assert rep.passed is True
    assert rep.n_hard_failures == 0


def test_dq_fails_on_negative_amount(silver_frames):
    s = _good_silver(silver_frames)
    s["bookings"] = s["bookings"].copy()
    s["bookings"].loc[0, "amount_vnd"] = -100  # vi phạm range hard
    rep = run_quality_checks(s, run_date="2026-06-01")
    assert rep.passed is False
    assert rep.n_hard_failures >= 1
    names = [r.name for r in rep.results if not r.passed and r.severity == "hard"]
    assert "range.bookings.amount_positive" in names


def test_dq_fails_on_orphan_payment(silver_frames):
    s = _good_silver(silver_frames)
    s["payments"] = s["payments"].copy()
    s["payments"].loc[0, "booking_id"] = "BK_KHONG_TON_TAI"
    rep = run_quality_checks(s, run_date="2026-06-01")
    assert rep.passed is False
    names = [r.name for r in rep.results if not r.passed]
    assert "ref.payments.booking_id" in names


def test_dq_fails_on_missing_schema():
    s = {
        "bookings": pd.DataFrame({"booking_id": ["B1"]}),  # thiếu cột
        "inventory": pd.DataFrame({"item_id": ["I1"], "capacity": [10], "is_current": [True]}),
        "customers": pd.DataFrame({"customer_id": ["C1"]}),
        "payments": pd.DataFrame(columns=["payment_id", "booking_id"]),
        "reviews": pd.DataFrame(columns=["review_id", "rating"]),
    }
    rep = run_quality_checks(s, run_date="2026-06-01")
    assert rep.passed is False


def test_dq_report_serializable(silver_frames):
    rep = run_quality_checks(_good_silver(silver_frames), run_date="2026-06-01")
    d = rep.to_dict()
    assert "checks" in d and isinstance(d["checks"], list)
    assert d["passed"] is True
