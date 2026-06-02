"""Test KPI aggregate với số liệu CHÍNH XÁC trên fixture cố định."""

from __future__ import annotations

import pytest

from cdr_batch.jobs.aggregate import (
    arpu_by_plan,
    call_type_distribution,
    revenue_by_province_day,
    top_data_towers,
)
from cdr_batch.jobs.enrich import add_peak_flag, join_subscribers


@pytest.fixture()
def enriched(cdr_df, subs_df):
    return join_subscribers(add_peak_flag(cdr_df), subs_df)


def test_arpu_by_plan_exact(enriched):
    """prepaid: (2400+1180+10240+590)/2 = 7205 ; postpaid: 5420/1 = 5420."""
    rows = {r["plan_type"]: r for r in arpu_by_plan(enriched).collect()}

    assert rows["prepaid"]["revenue_vnd"] == 14410
    assert rows["prepaid"]["num_subscribers"] == 2
    assert rows["prepaid"]["arpu_vnd"] == 7205

    assert rows["postpaid"]["revenue_vnd"] == 5420
    assert rows["postpaid"]["num_subscribers"] == 1
    assert rows["postpaid"]["arpu_vnd"] == 5420


def test_revenue_per_province_exact(enriched):
    """Doanh thu & phút gọi VOICE theo tỉnh (tất cả cùng ngày 2026-01-01)."""
    rows = {r["province"]: r for r in revenue_by_province_day(enriched).collect()}

    # Ha Noi: VOICE 120+60=180s=3.0 phút, revenue 2400+1180=3580
    assert rows["Ha Noi"]["total_voice_min"] == 3.0
    assert rows["Ha Noi"]["revenue_vnd"] == 3580
    assert rows["Ha Noi"]["num_cdr"] == 2

    # Ho Chi Minh: không VOICE => 0 phút, revenue 300+5120=5420
    assert rows["Ho Chi Minh"]["total_voice_min"] == 0.0
    assert rows["Ho Chi Minh"]["revenue_vnd"] == 5420

    # Da Nang: VOICE 30s=0.5 phút, revenue 10240+590=10830
    assert rows["Da Nang"]["total_voice_min"] == 0.5
    assert rows["Da Nang"]["revenue_vnd"] == 10830


def test_top_data_towers(enriched):
    """Chỉ DATA mới tính. Tower DAN-0002 (2MB) > HCM-0005 (1MB)."""
    rows = top_data_towers(enriched).collect()
    towers = [r["cell_tower"] for r in rows]
    assert towers[0] == "DAN-0002"
    assert towers[1] == "HCM-0005"
    by_tower = {r["cell_tower"]: r["total_bytes"] for r in rows}
    assert by_tower["DAN-0002"] == 2_097_152
    assert by_tower["HCM-0005"] == 1_048_576


def test_call_type_distribution(enriched):
    """3 VOICE, 1 SMS, 2 DATA trên 6 CDR."""
    rows = {r["call_type"]: r for r in call_type_distribution(enriched).collect()}
    assert rows["VOICE"]["cnt"] == 3
    assert rows["DATA"]["cnt"] == 2
    assert rows["SMS"]["cnt"] == 1
    assert rows["VOICE"]["pct"] == 50.0
