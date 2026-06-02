"""Test marts dựng trong DuckDB trên dữ liệu fixture -> assert KPI CHÍNH XÁC.

Số liệu kỳ vọng được tính tay trong conftest.py (xem docstring fixture).
"""

from __future__ import annotations


def _scalar(con, sql):
    return con.execute(sql).fetchone()[0]


# ---------------------------------------------------------------------
# Star schema dựng đúng
# ---------------------------------------------------------------------
def test_fact_grain_and_rowcount(serving_db):
    # 7 line items
    assert _scalar(serving_db, "SELECT COUNT(*) FROM fact_sales") == 7
    # 4 đơn duy nhất
    assert _scalar(serving_db, "SELECT COUNT(DISTINCT order_id) FROM fact_sales") == 4


def test_dim_customer_has_walkin_member(serving_db):
    # dim_customer phải có member 'Khách vãng lai' (nk=0) + 2 KH loyalty = 3
    assert _scalar(serving_db, "SELECT COUNT(*) FROM dim_customer") == 3
    assert (
        _scalar(
            serving_db,
            "SELECT COUNT(*) FROM dim_customer WHERE customer_nk = 0",
        )
        == 1
    )


def test_fact_joins_all_dims(serving_db):
    # Không có dòng fact nào mất join (surrogate key đầy đđủ)
    orphan = _scalar(
        serving_db,
        "SELECT COUNT(*) FROM fact_sales f "
        "LEFT JOIN dim_store s ON s.store_key=f.store_key "
        "WHERE s.store_key IS NULL",
    )
    assert orphan == 0


# ---------------------------------------------------------------------
# KPI tổng
# ---------------------------------------------------------------------
def test_total_revenue(serving_db):
    assert _scalar(serving_db, "SELECT SUM(line_amount) FROM fact_sales") == 840000


def test_aov(serving_db):
    aov = _scalar(
        serving_db,
        "SELECT SUM(line_amount)*1.0/COUNT(DISTINCT order_id) FROM fact_sales",
    )
    assert aov == 210000.0


# ---------------------------------------------------------------------
# mart_daily_sales
# ---------------------------------------------------------------------
def test_mart_daily_revenue_by_day(serving_db):
    rows = serving_db.execute(
        "SELECT order_date, SUM(revenue) r FROM mart_daily_sales "
        "GROUP BY order_date ORDER BY order_date"
    ).fetchall()
    # 2026-05-01: O1(250k)+O2(120k)=370k ; 2026-05-02: O3(150k)+O4(320k)=470k
    by_day = {str(d): r for d, r in rows}
    assert by_day["2026-05-01"] == 370000
    assert by_day["2026-05-02"] == 470000


def test_mart_daily_total_matches_fact(serving_db):
    total = _scalar(serving_db, "SELECT SUM(revenue) FROM mart_daily_sales")
    assert total == 840000


# ---------------------------------------------------------------------
# mart_top_products
# ---------------------------------------------------------------------
def test_top_products_revenue(serving_db):
    rows = serving_db.execute(
        "SELECT product_name, revenue FROM mart_top_products ORDER BY revenue DESC, product_name"
    ).fetchall()
    rev = dict(rows)
    assert rev["Gạo"] == 300000
    assert rev["Coca"] == 300000
    assert rev["Bột giặt"] == 240000
    # Gạo & Coca đồng hạng 1 (rank=1), Bột giặt rank=3
    ranks = dict(
        serving_db.execute("SELECT product_name, revenue_rank FROM mart_top_products").fetchall()
    )
    assert ranks["Gạo"] == 1
    assert ranks["Coca"] == 1
    assert ranks["Bột giặt"] == 3


# ---------------------------------------------------------------------
# mart_basket_size
# ---------------------------------------------------------------------
def test_basket_size_by_store(serving_db):
    rows = serving_db.execute(
        "SELECT store_name, avg_basket_size FROM mart_basket_size ORDER BY store_name"
    ).fetchall()
    basket = dict(rows)
    assert basket["CH Hà Nội"] == 1.5  # 3 lines / 2 orders
    assert basket["CH HCM"] == 2.0  # 4 lines / 2 orders


# ---------------------------------------------------------------------
# mart_customer_rfm
# ---------------------------------------------------------------------
def test_rfm_excludes_walkin(serving_db):
    # Chỉ 2 KH loyalty trong RFM
    assert _scalar(serving_db, "SELECT COUNT(*) FROM mart_customer_rfm") == 2


def test_rfm_values(serving_db):
    rows = serving_db.execute(
        "SELECT customer_name, recency_days, frequency, monetary "
        "FROM mart_customer_rfm ORDER BY customer_name"
    ).fetchall()
    by_name = {r[0]: r[1:] for r in rows}
    # An: recency=0, freq=2, monetary=400000
    assert by_name["An"] == (0, 2, 400000)
    # Bình: recency=1, freq=1, monetary=120000
    assert by_name["Bình"] == (1, 1, 120000)


def test_rfm_bands_in_range(serving_db):
    rows = serving_db.execute("SELECT r_band, f_band, m_band FROM mart_customer_rfm").fetchall()
    for r, f, m in rows:
        assert 1 <= r <= 4
        assert 1 <= f <= 4
        assert 1 <= m <= 4
