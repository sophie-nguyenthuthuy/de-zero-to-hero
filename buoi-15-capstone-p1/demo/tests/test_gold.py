"""Test GOLD: KPI chính xác trên bộ dữ liệu vàng (cả pandas lẫn DuckDB SQL)."""

from __future__ import annotations

from dulichviet.transforms.gold import (
    aov,
    customer_cohort,
    gmv_by_destination_month,
    occupancy_by_item,
    review_sentiment,
    top_tours,
)


def test_gmv_by_destination_month(silver_frames):
    g = gmv_by_destination_month(silver_frames["bookings"])
    d = {(r.destination, r.booked_month): r.gmv_vnd for r in g.itertuples()}
    assert d[("Hạ Long", "2026-05")] == 10_000_000
    assert d[("Hội An", "2026-05")] == 3_500_000
    assert d[("Đà Lạt", "2026-05")] == 11_000_000
    assert d[("Phú Quốc", "2026-06")] == 14_000_000
    # cancelled (BK009 Hạ Long 2026-06) KHÔNG được tính
    assert ("Hạ Long", "2026-06") not in d


def test_aov(silver_frames):
    # 8 booking confirmed, tổng 38.5M -> AOV = 4,812,500
    assert aov(silver_frames["bookings"]) == 4_812_500.0


def test_occupancy(silver_frames):
    occ = occupancy_by_item(silver_frames["bookings"], silver_frames["inventory"])
    by_item = occ.set_index("item_id")
    # H01: 2 đêm (BK001, BK009 cancelled không tính) / capacity 200 = 1.0%
    assert by_item.loc["H01", "nights_sold"] == 2
    assert by_item.loc["H01", "occupancy_pct"] == 1.0
    # H05: BK008 2 đêm / 300 = 0.67%
    assert by_item.loc["H05", "nights_sold"] == 2


def test_review_sentiment(silver_frames):
    s = review_sentiment(silver_frames["reviews"])
    d = {r.sentiment: r.n_reviews for r in s.itertuples()}
    # R01 pos, R02 pos, R03 neg, R04 pos, R05 neg
    assert d.get("positive") == 3
    assert d.get("negative") == 2


def test_top_tours(silver_frames):
    t = top_tours(silver_frames["bookings"], silver_frames["inventory"])
    # T03 Phú Quốc 9M cao nhất
    assert t.iloc[0]["item_id"] == "T03"
    assert t.iloc[0]["revenue_vnd"] == 9_000_000


def test_customer_cohort(silver_frames):
    c = customer_cohort(silver_frames["bookings"], silver_frames["customers"])
    assert (c["n_customers"] > 0).all()
    # tổng GMV cohort = tổng GMV confirmed = 38.5M
    assert c["gmv_vnd"].sum() == 38_500_000


def test_gold_sql_matches_pandas(silver_frames, tmp_path):
    """Chạy mart SQL trên DuckDB và đối chiếu vài KPI với pandas."""
    import duckdb

    from dulichviet.config import SETTINGS
    from dulichviet.warehouse import GOLD_MARTS

    silver_dir = SETTINGS.silver_dir  # đã được set qua DLV_DATA_DIR trong fixture
    con = duckdb.connect(str(tmp_path / "wh.duckdb"))
    for t in ("bookings", "inventory", "customers", "reviews", "payments"):
        p = (silver_dir / f"{t}.parquet").as_posix()
        con.execute(f"CREATE OR REPLACE VIEW silver_{t} AS SELECT * FROM read_parquet('{p}')")

    sql_dir = SETTINGS.sql_dir
    sql_map = dict(GOLD_MARTS)
    aov_sql = (sql_dir / sql_map["aov"]).read_text(encoding="utf-8")
    row = con.execute(aov_sql).fetchone()
    assert int(row[0]) == 4_812_500  # aov_vnd
    assert row[1] == 8  # n_orders
    assert row[2] == 38_500_000  # gmv_vnd
    con.close()
