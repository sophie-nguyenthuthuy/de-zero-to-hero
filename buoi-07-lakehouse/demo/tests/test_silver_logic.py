"""Test lõi logic SILVER (clean / standardize / dedupe / MERGE upsert) — pure pandas."""

from __future__ import annotations

import pandas as pd

from lakehouse import transforms


def test_standardize_district_variants():
    assert transforms.standardize_district("quan 1") == "Quận 1"
    assert transforms.standardize_district("Q.1") == "Quận 1"
    assert transforms.standardize_district("Quận  1") == "Quận 1"
    assert transforms.standardize_district("binh thanh") == "Bình Thạnh"
    assert transforms.standardize_district("cau giay") == "Cầu Giấy"
    assert transforms.standardize_district(None) == "Không rõ"


def test_normalize_status():
    assert transforms.normalize_status("Còn") == "con"
    assert transforms.normalize_status("available") == "con"
    assert transforms.normalize_status("Đã bán") == "sold"
    assert transforms.normalize_status(None) == "con"


def test_clean_removes_dirty_records(raw_bronze):
    cleaned = transforms.clean_listings(raw_bronze)
    # L003 (giá âm) và L004 (diện tích 0) bị loại
    assert set(cleaned["listing_id"]) == {"L001", "L002", "L005"}
    # district đã chuẩn hoá
    assert "quan 1" not in cleaned["district"].tolist()
    assert "Quận 1" in cleaned["district"].tolist()
    # status đã chuẩn hoá về con/sold
    assert set(cleaned["status"]).issubset({"con", "sold"})
    # có cột partition month
    assert "month" in cleaned.columns
    assert cleaned["month"].iloc[0].startswith("2026-05")


def test_clean_typecast(raw_bronze):
    cleaned = transforms.clean_listings(raw_bronze)
    assert cleaned["price_vnd"].dtype == "int64"
    assert pd.api.types.is_float_dtype(cleaned["area_m2"])
    assert pd.api.types.is_integer_dtype(cleaned["bedrooms"])


def test_dedupe_keeps_latest(raw_bronze):
    cleaned = transforms.clean_listings(raw_bronze)
    deduped = transforms.dedupe_latest(cleaned)
    # L001 còn đúng 1 dòng, là bản mới nhất (2026-05-03, giá 4.2 tỷ, sold)
    assert deduped["listing_id"].is_unique
    l001 = deduped[deduped["listing_id"] == "L001"].iloc[0]
    assert l001["crawl_date"] == "2026-05-03"
    assert l001["price_vnd"] == 4_200_000_000
    assert l001["status"] == "sold"


def test_merge_upsert_updates_and_inserts():
    target = pd.DataFrame(
        [
            dict(listing_id="L001", price_vnd=100, crawl_date="2026-05-01"),
            dict(listing_id="L002", price_vnd=200, crawl_date="2026-05-01"),
        ]
    )
    source = pd.DataFrame(
        [
            # update L001 (mới hơn), insert L003
            dict(listing_id="L001", price_vnd=150, crawl_date="2026-05-05"),
            dict(listing_id="L003", price_vnd=300, crawl_date="2026-05-05"),
        ]
    )
    merged = transforms.merge_upsert(target, source)
    assert merged["listing_id"].is_unique
    assert set(merged["listing_id"]) == {"L001", "L002", "L003"}
    assert merged.set_index("listing_id").loc["L001", "price_vnd"] == 150  # đã UPDATE
    assert merged.set_index("listing_id").loc["L002", "price_vnd"] == 200  # giữ nguyên


def test_build_silver_endtoend(raw_bronze):
    silver = transforms.build_silver(raw_bronze)
    assert silver["listing_id"].is_unique
    assert len(silver) == 3  # 3 tin sạch, không trùng
