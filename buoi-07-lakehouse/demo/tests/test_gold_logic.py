"""Test lõi logic GOLD (aggregates) — pure pandas trên fixture nhỏ."""

from __future__ import annotations

from lakehouse import transforms


def _silver(raw_bronze):
    return transforms.build_silver(raw_bronze)


def test_price_per_m2_by_district(raw_bronze):
    silver = _silver(raw_bronze)
    g = transforms.gold_price_per_m2_by_district(silver)
    # mỗi (province, district) là 1 dòng
    assert g["n_listings"].sum() == len(silver)
    q1 = g[(g["province"] == "Hồ Chí Minh") & (g["district"] == "Quận 1")].iloc[0]
    # L001: 4.2 tỷ / 50 m2 = 84,000,000 đ/m2
    assert q1["avg_price_per_m2"] == 84_000_000
    assert q1["n_listings"] == 1


def test_count_by_property_type(raw_bronze):
    silver = _silver(raw_bronze)
    g = transforms.gold_count_by_property_type(silver)
    counts = dict(zip(g["property_type"], g["n_listings"], strict=True))
    # L001 can_ho, L002 nha_pho, L005 dat_nen
    assert counts == {"can_ho": 1, "nha_pho": 1, "dat_nen": 1}


def test_sold_ratio_by_province(raw_bronze):
    silver = _silver(raw_bronze)
    g = transforms.gold_sold_ratio_by_province(silver)
    by_prov = g.set_index("province")
    # HCM: L001(sold), L002(con) -> 0.5 ; HN: L005(sold) -> 1.0
    assert by_prov.loc["Hồ Chí Minh", "sold_ratio"] == 0.5
    assert by_prov.loc["Hà Nội", "sold_ratio"] == 1.0


def test_price_volatility(price_history):
    g = transforms.gold_price_volatility(price_history)
    by_lid = g.set_index("listing_id")
    # L001: +5% (4.0->4.2 tỷ)
    assert round(by_lid.loc["L001", "avg_pct_change"], 2) == 5.00
    assert by_lid.loc["L001", "n_changes"] == 1
    # L002: -5% rồi +10% -> trung bình +2.5%
    assert round(by_lid.loc["L002", "avg_pct_change"], 2) == 2.50
    assert by_lid.loc["L002", "n_changes"] == 2
    assert by_lid.loc["L002", "last_new_price_vnd"] == 12_540_000_000


def test_price_volatility_empty():
    import pandas as pd

    g = transforms.gold_price_volatility(
        pd.DataFrame(columns=["listing_id", "change_date", "old_price_vnd", "new_price_vnd"])
    )
    assert g.empty
