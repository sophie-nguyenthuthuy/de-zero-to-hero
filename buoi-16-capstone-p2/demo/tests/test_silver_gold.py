"""Test marts batch — KPI chính xác trên dữ liệu deterministic (seed=42, 600 booking).

Ground-truth được tính ĐỘC LẬP từ raw/bookings.csv bằng đúng quy tắc lọc của silver
(confirmed & amount>0 & nights>0). Như vậy test vừa CHÍNH XÁC vừa không phụ thuộc
giá trị "magic" hard-code — đảm bảo khớp với pipeline.
"""

from __future__ import annotations

import csv

import duckdb


def _expected_silver(config) -> tuple[int, int]:
    """Đếm số booking hợp lệ + tổng doanh thu trực tiếp từ raw CSV."""
    n, rev = 0, 0
    with open(config.RAW_DIR / "bookings.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            amount = int(row["amount_vnd"])
            nights = int(row["nights"])
            if row["status"] == "confirmed" and amount > 0 and nights > 0:
                n += 1
                rev += amount
    return n, rev


def test_silver_filters_dirty_rows(built_warehouse):
    config, kpi = built_warehouse
    con = duckdb.connect(str(config.DUCKDB_PATH))
    try:
        # silver không còn amount<=0 hay nights<=0
        bad = con.execute(
            "SELECT COUNT(*) FROM silver.bookings WHERE amount_vnd <= 0 OR nights <= 0"
        ).fetchone()[0]
        assert bad == 0
        # chỉ giữ confirmed
        non_conf = con.execute(
            "SELECT COUNT(*) FROM silver.bookings WHERE status <> 'confirmed'"
        ).fetchone()[0]
        assert non_conf == 0
    finally:
        con.close()


def test_silver_count_and_revenue_exact(built_warehouse):
    config, kpi = built_warehouse
    con = duckdb.connect(str(config.DUCKDB_PATH))
    try:
        row = con.execute("SELECT COUNT(*), SUM(amount_vnd) FROM silver.bookings").fetchone()
    finally:
        con.close()
    n, rev = int(row[0]), int(row[1])
    exp_n, exp_rev = _expected_silver(config)
    # khớp ground-truth tính độc lập từ raw CSV (deterministic seed=42)
    assert n == exp_n
    assert rev == exp_rev
    assert kpi == {"valid_bookings": exp_n, "total_revenue_vnd": exp_rev}


def test_gold_destination_mart_consistent(built_warehouse):
    config, _ = built_warehouse
    con = duckdb.connect(str(config.DUCKDB_PATH))
    try:
        # tổng gold == tổng silver
        g = con.execute(
            "SELECT SUM(revenue_vnd), SUM(bookings) FROM gold.mart_destination"
        ).fetchone()
        s = con.execute("SELECT SUM(amount_vnd), COUNT(*) FROM silver.bookings").fetchone()
        assert int(g[0]) == int(s[0])
        assert int(g[1]) == int(s[1])
        # đủ 7 điểm đến
        ndest = con.execute("SELECT COUNT(*) FROM gold.mart_destination").fetchone()[0]
        assert ndest == 7
    finally:
        con.close()


def test_marts_exported_to_parquet(built_warehouse):
    config, _ = built_warehouse
    for m in ("mart_destination", "mart_daily_revenue", "mart_channel"):
        assert (config.MARTS_DIR / f"{m}.parquet").exists()
