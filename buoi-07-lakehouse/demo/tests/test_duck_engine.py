"""Test đường chạy LOCAL bằng DuckEngine (Parquet) end-to-end trên warehouse tạm.

Đảm bảo fallback không-Docker chạy được: bronze append -> silver MERGE upsert
(partition province/month) -> gold aggregates, không cần Spark/MinIO/Trino.
"""

from __future__ import annotations

import pandas as pd
import pytest

from lakehouse import transforms

duckdb = pytest.importorskip("duckdb")


@pytest.fixture
def duck_engine(tmp_path, monkeypatch):
    from lakehouse import engine as engine_mod

    eng = engine_mod.DuckEngine(warehouse=tmp_path / "wh")
    return eng


def test_bronze_append_and_read(duck_engine, raw_bronze):
    # append 2 batch -> bronze giữ NGUYÊN cả record bẩn (append-only)
    duck_engine.write_bronze(raw_bronze.iloc[:3], "listings")
    duck_engine.write_bronze(raw_bronze.iloc[3:], "listings")
    out = duck_engine.read_bronze("listings")
    assert len(out) == len(raw_bronze)


def test_silver_upsert_partition_and_gold(duck_engine, raw_bronze, price_history):
    cleaned = transforms.clean_listings(raw_bronze)
    # đợt 1: ngày sớm, đợt 2: ngày muộn -> đợt 2 UPDATE L001
    b1 = transforms.dedupe_latest(cleaned[cleaned["crawl_date"] < "2026-05-03"])
    b2 = transforms.dedupe_latest(cleaned[cleaned["crawl_date"] >= "2026-05-03"])
    duck_engine.upsert_silver(b1, "listings", keys=["listing_id"])
    duck_engine.upsert_silver(b2, "listings", keys=["listing_id"])

    silver = duck_engine.read_silver("listings")
    assert silver["listing_id"].is_unique
    # L001 phải là bản mới nhất sau upsert
    l001 = silver[silver["listing_id"] == "L001"].iloc[0]
    assert l001["price_vnd"] == 4_200_000_000
    assert l001["status"] == "sold"

    # partition Hive-style được tạo trên đĩa
    silver_dir = duck_engine.wh / "silver" / "listings"
    parts = [p.name for p in silver_dir.glob("province=*")]
    assert any(p.startswith("province=") for p in parts)

    # gold chạy được
    duck_engine.write_bronze(price_history, "price_history")
    g = transforms.gold_price_per_m2_by_district(silver)
    duck_engine.write_gold(g, "price_per_m2_by_district")
    back = duck_engine.read_gold("price_per_m2_by_district")
    assert not back.empty
    assert "avg_price_per_m2" in back.columns


def test_empty_reads(duck_engine):
    assert duck_engine.read_bronze("nope").empty
    assert duck_engine.read_silver("nope").empty
    assert isinstance(duck_engine.read_gold("nope"), pd.DataFrame)
