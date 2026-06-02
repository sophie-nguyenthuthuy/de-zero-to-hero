"""Test semantic layer: metric SQL resolve được + trả đúng giá trị.

Chạy biểu thức metric (từ semantic.py) lên view fact_sales_enriched,
khẳng định kết quả khớp số liệu fixture tính tay.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from serving import semantic  # noqa: E402


def _one(con, sql):
    return con.execute(sql).fetchone()


# ---------------------------------------------------------------------
# Định nghĩa metric
# ---------------------------------------------------------------------
def test_metric_registry_complete():
    for name in ["revenue", "orders", "units", "aov", "basket_size"]:
        m = semantic.get_metric(name)
        assert m.name == name
        assert m.sql  # có biểu thức SQL


def test_unknown_metric_raises():
    with pytest.raises(KeyError):
        semantic.get_metric("khong_ton_tai")


def test_metric_expr_has_alias():
    assert semantic.metric_expr("revenue") == "SUM(f.line_amount) AS revenue"


def test_list_metrics_shape():
    items = semantic.list_metrics()
    names = {i["name"] for i in items}
    assert {"revenue", "aov", "basket_size"} <= names
    for i in items:
        assert {"name", "label", "description", "sql"} <= set(i)


# ---------------------------------------------------------------------
# build_query sinh SQL hợp lệ + chạy đúng số
# ---------------------------------------------------------------------
def test_build_query_structure():
    sql = semantic.build_query(
        ["revenue", "orders"],
        fact_table="fact_sales_enriched",
        dimensions=["order_date"],
        order_by="order_date",
    )
    assert "SUM(f.line_amount) AS revenue" in sql
    assert "COUNT(DISTINCT f.order_id) AS orders" in sql
    assert "GROUP BY order_date" in sql


def test_revenue_metric_resolves(serving_db):
    sql = semantic.build_query(["revenue"], fact_table="fact_sales_enriched")
    assert _one(serving_db, sql)[0] == 840000


def test_orders_metric_resolves(serving_db):
    sql = semantic.build_query(["orders"], fact_table="fact_sales_enriched")
    assert _one(serving_db, sql)[0] == 4


def test_aov_metric_resolves(serving_db):
    sql = semantic.build_query(["aov"], fact_table="fact_sales_enriched")
    assert _one(serving_db, sql)[0] == 210000.0


def test_basket_size_metric_resolves(serving_db):
    sql = semantic.build_query(["basket_size"], fact_table="fact_sales_enriched")
    assert _one(serving_db, sql)[0] == 1.75  # 7 lines / 4 orders


def test_units_metric_resolves(serving_db):
    # tổng quantity = 2+1+1+3+1+2+1 = 11
    sql = semantic.build_query(["units"], fact_table="fact_sales_enriched")
    assert _one(serving_db, sql)[0] == 11


def test_metric_grouped_by_dimension(serving_db):
    # revenue theo category
    sql = semantic.build_query(
        ["revenue"],
        fact_table="fact_sales_enriched",
        dimensions=["category"],
        order_by="category",
    )
    rows = dict(serving_db.execute(sql).fetchall())
    # Thực phẩm = Gạo 300k ; Đồ uống = Coca 300k ; Hoá mỹ phẩm = Bột giặt 240k
    assert rows["Thực phẩm"] == 300000
    assert rows["Đồ uống"] == 300000
    assert rows["Hoá mỹ phẩm"] == 240000


def test_semantic_matches_mart(serving_db):
    """Cùng 1 metric -> semantic layer và mart phải cho cùng kết quả."""
    sem_rev = _one(
        serving_db,
        semantic.build_query(["revenue"], fact_table="fact_sales_enriched"),
    )[0]
    mart_rev = serving_db.execute("SELECT SUM(revenue) FROM mart_daily_sales").fetchone()[0]
    assert sem_rev == mart_rev
