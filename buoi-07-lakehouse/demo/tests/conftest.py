"""Fixtures dùng chung cho test medallion (pandas, không cần hạ tầng)."""

from __future__ import annotations

import pandas as pd
import pytest


@pytest.fixture
def raw_bronze() -> pd.DataFrame:
    """Bronze thô có record bẩn + listing_id trùng giữa các ngày (để test clean/dedupe)."""
    return pd.DataFrame(
        [
            # L001 xuất hiện 2 ngày -> upsert giữ bản mới nhất (giá 4.2 tỷ, đã bán)
            dict(
                listing_id="L001",
                title="Căn hộ Q1",
                property_type="can_ho",
                province="Hồ Chí Minh",
                district="quan 1",
                area_m2=50.0,
                price_vnd=4_000_000_000,
                bedrooms=2,
                status="Còn",
                agent_id="AG001",
                crawl_date="2026-05-01",
            ),
            dict(
                listing_id="L001",
                title="Căn hộ Q1",
                property_type="can_ho",
                province="Hồ Chí Minh",
                district="Q.1",
                area_m2=50.0,
                price_vnd=4_200_000_000,
                bedrooms=2,
                status="Đã bán",
                agent_id="AG001",
                crawl_date="2026-05-03",
            ),
            # L002 bình thường
            dict(
                listing_id="L002",
                title="Nhà phố BT",
                property_type="nha_pho",
                province="Hồ Chí Minh",
                district="binh thanh",
                area_m2=80.0,
                price_vnd=12_000_000_000,
                bedrooms=4,
                status="available",
                agent_id="AG002",
                crawl_date="2026-05-02",
            ),
            # L003 BẨN: giá âm -> bị loại
            dict(
                listing_id="L003",
                title="Đất nền",
                property_type="dat_nen",
                province="Hà Nội",
                district="cau giay",
                area_m2=100.0,
                price_vnd=-5_000_000_000,
                bedrooms=0,
                status="con",
                agent_id="AG003",
                crawl_date="2026-05-01",
            ),
            # L004 BẨN: diện tích 0 -> bị loại
            dict(
                listing_id="L004",
                title="Căn hộ",
                property_type="can_ho",
                province="Hà Nội",
                district="Cầu Giấy",
                area_m2=0.0,
                price_vnd=3_000_000_000,
                bedrooms=1,
                status="con",
                agent_id="AG004",
                crawl_date="2026-05-02",
            ),
            # L005 Hà Nội sạch
            dict(
                listing_id="L005",
                title="Đất Cầu Giấy",
                property_type="dat_nen",
                province="Hà Nội",
                district="cau giay",
                area_m2=120.0,
                price_vnd=18_000_000_000,
                bedrooms=0,
                status="Đã bán",
                agent_id="AG005",
                crawl_date="2026-05-02",
            ),
        ]
    )


@pytest.fixture
def price_history() -> pd.DataFrame:
    return pd.DataFrame(
        [
            dict(
                listing_id="L001",
                change_date="2026-05-03",
                old_price_vnd=4_000_000_000,
                new_price_vnd=4_200_000_000,
            ),
            dict(
                listing_id="L002",
                change_date="2026-05-04",
                old_price_vnd=12_000_000_000,
                new_price_vnd=11_400_000_000,
            ),
            dict(
                listing_id="L002",
                change_date="2026-05-06",
                old_price_vnd=11_400_000_000,
                new_price_vnd=12_540_000_000,
            ),
        ]
    )
