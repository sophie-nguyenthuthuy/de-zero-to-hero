"""Test các transformation thuần của job enrich trên DataFrame nhỏ."""

from __future__ import annotations

from cdr_batch.jobs.enrich import add_peak_flag, join_subscribers


def test_peak_offpeak_flag(cdr_df):
    """Giờ 8-10 & 18-20 = peak; còn lại offpeak."""
    out = {r["cdr_id"]: r["period"] for r in add_peak_flag(cdr_df).collect()}
    assert out["C001"] == "peak"  # 09:30
    assert out["C002"] == "offpeak"  # 14:00
    assert out["C003"] == "peak"  # 19:15
    assert out["C004"] == "offpeak"  # 02:00
    assert out["C005"] == "peak"  # 20:45
    assert out["C006"] == "offpeak"  # 23:00


def test_join_keeps_all_cdr_and_maps_plan(cdr_df, subs_df):
    """Left broadcast join: giữ đủ 6 CDR và gắn đúng plan_type theo caller."""
    joined = join_subscribers(add_peak_flag(cdr_df), subs_df)
    assert joined.count() == 6

    plan = {r["cdr_id"]: r["plan_type"] for r in joined.collect()}
    assert plan["C001"] == "prepaid"  # caller 0901111111
    assert plan["C003"] == "postpaid"  # caller 0902222222
    assert plan["C005"] == "prepaid"  # caller 0903333333


def test_join_does_not_duplicate_rows(cdr_df, subs_df):
    """Mỗi caller chỉ có 1 dòng trong dim => không nhân bản CDR."""
    joined = join_subscribers(add_peak_flag(cdr_df), subs_df)
    # Không có msisdn cột thừa từ dim sau khi drop.
    assert "msisdn" not in joined.columns
